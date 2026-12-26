"""Live macroblock feedback. All images are contiguous BGR, owned by the pipeline."""
from dataclasses import dataclass
from fractions import Fraction
from math import sin, cos, ceil
from pathlib import Path
import av
import cv2 as cv
import numpy as np

cv.setNumThreads(4)

@dataclass(frozen=True)
class Effect:
    mode: int = 0
    gain: int = 210
    block: int = 16
    persistence: int = 91
    sensitivity: int = 75
    split: int = 0
    mix: int = 100

PRESETS = {
    "Classic mosh": Effect(),
    "Broken signal": Effect(0,255,32,93,76,6,100),
    "Slow dissolve": Effect(0,120,8,66,50,0,85),
    "Vector bloom": Effect(1,145,12,94,58,1,100),
    "Color bleed": Effect(1,195,24,80,70,12,90),
    "Pixel rain": Effect(2,205,10,89,80,3,100),
}

class Recovery:
    """Decode real camera P-frames against a deliberately different reference."""
    def __init__(self, shown, raw, fps):
        h,w = raw.shape[:2]
        encoder = self.encoder = av.CodecContext.create("libx264","w")
        encoder.width,encoder.height = w,h
        encoder.pix_fmt = "yuv420p"
        encoder.time_base = Fraction(1,fps)
        encoder.framerate = Fraction(fps)
        encoder.thread_count = 6 if w*h*fps > 1280*720*30 else 4
        encoder.options = {
            "preset": "ultrafast" if w*h*fps > 1280*720*30 else "veryfast",
            "tune": "zerolatency",
            "qp": "23",
            "x264-params": ("ref=1:scenecut=0:keyint=infinite:bframes=0:"
                            "weightp=0:mbtree=0:rc-lookahead=0:sync-lookahead=0"),
        }
        self.decoder = av.CodecContext.create("h264","r")
        self.decoder.thread_count = encoder.thread_count
        self.decoder.thread_type = "SLICE"
        self.index = self.clean_frames = 0
        self.strength = 1.0
        self.previous = self.thumbnail(raw)

        # Both I-frames reset the same stream. The decoder sees only the
        # glitched one, the encoder predicts from the clean one. Each P-frame
        # then moves *previously decoded* pixels and adds real camera detail.
        self.decode(self.encode(shown,key=True))
        self.encode(raw,key=True)

    def encode(self,frame,key=False):
        yuv = cv.cvtColor(frame,cv.COLOR_BGR2YUV_I420)
        sample = av.VideoFrame.from_numpy_buffer(yuv,format="yuv420p")
        sample.pts = self.index
        self.index += 1
        if key:
            sample.pict_type = av.video.frame.PictureType.I
        packet, = self.encoder.encode(sample)
        return packet

    def decode(self,packet):
        frame, = self.decoder.decode(packet)
        return frame

    @staticmethod
    def thumbnail(frame):
        sample = cv.resize(frame,(160,90),interpolation=cv.INTER_LINEAR)
        return cv.GaussianBlur(cv.cvtColor(sample,cv.COLOR_BGR2GRAY),(3,3),0)

    def advance(self,raw):
        packet = self.encode(raw)
        if packet.is_keyframe:
            return None
        decoded = self.decode(packet)
        result = cv.cvtColor(decoded.to_ndarray(),cv.COLOR_YUV2BGR_I420)
        # A long run of inter frames can carry a strong color/brightness
        # error even after detail has returned. Reduce it with accumulated
        # scene motion. This is a single gain, never a screen-space mask.
        current = self.thumbnail(raw)
        change = cv.absdiff(current,self.previous).astype('f')
        self.previous = current
        activity = float(np.clip((change-6)/24,0,1).mean())
        self.strength *= 1-min(.025,activity*.28)
        if self.strength < .02:
            return None
        cv.addWeighted(result,self.strength,raw,1-self.strength,0,dst=result)
        # Once the images agree across the scene, release the codec. A single
        # quiet frame must not discard a lingering patch on a moving subject.
        # Sample matching pixels for the convergence test only.
        delta = cv.absdiff(cv.resize(result,(320,184),interpolation=cv.INTER_NEAREST),
                           cv.resize(raw,(320,184),interpolation=cv.INTER_NEAREST))
        tiles = cv.resize(delta,(40,23),interpolation=cv.INTER_AREA)
        clean = tiles.mean() < 4 and tiles.max() < 18
        self.clean_frames = self.clean_frames + 1 if clean else 0
        return None if self.clean_frames >= 8 else result

class Mosher:
    def __init__(self, size, fps=30):
        self.w,self.h = size
        self.fps = fps
        self.scale = self.w / 384
        self.dis = cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_ULTRAFAST)
        self.dis.setFinestScale(1)
        self.dis.setPatchStride(4)
        self.rng = np.random.default_rng()
        self.base = np.indices((self.h,self.w),np.int16)[::-1].transpose(1,2,0).copy()
        self.reset()

    def reset(self):
        self.previous = self.memory = self.echo = self.grid = None
        self.last_raw = self.last_output = self.recovery = None

    def release(self, frame):
        if self.last_output is None:
            return frame
        if self.recovery is None:
            if self.last_raw is self.last_output or cv.norm(self.last_raw,self.last_output,cv.NORM_INF)==0:
                self.reset()
                return frame
            self.recovery = Recovery(self.last_output,self.last_raw,self.fps)
            self.last_raw = self.memory = self.echo = self.grid = None
        result = self.recovery.advance(frame)
        if result is None:
            self.reset()
            return frame
        self.last_output = result
        return result

    def process(self, frame, fx, enabled):
        if not enabled:
            return self.release(frame)
        gray = cv.cvtColor(cv.resize(frame,(384,216),interpolation=cv.INTER_LINEAR),cv.COLOR_BGR2GRAY)
        self.last_raw = frame
        if self.recovery is not None:
            # Use the latest moving image as the new seed, never the old still.
            self.memory = self.last_output
            self.previous = gray
            self.recovery = None
            return self.memory
        old,self.previous = self.previous,gray
        if old is None:
            self.memory = frame
            self.last_output = frame
            return frame
        grid = (ceil(self.w/fx.block),ceil(self.h/fx.block))
        # Estimate current -> previous displacements. Use one integer vector per
        # macroblock to preserve sharp edges even after hundreds of generations.
        motion = self.dis.calc(gray,old,None)
        flow = cv.resize(motion, grid, interpolation=cv.INTER_AREA)
        speed = cv.magnitude(flow[:,:,0],flow[:,:,1])
        change = cv.resize(cv.absdiff(gray,old),grid,interpolation=cv.INTER_AREA)
        if self.grid != (grid,fx.mode):
            self.grid = (grid,fx.mode)
            self.echo = np.zeros_like(flow)
            self.activity = np.zeros_like(speed)
            self.weight = self.rng.uniform(.25,1.4,speed.shape).astype('f')
        threshold = .06 + (100-fx.sensitivity)**2*.00028
        moving = (speed>threshold) & (change > (100-fx.sensitivity)*.055)
        flow[~moving] = 0
        self.activity *= .92
        self.activity[moving] = 1
        if fx.mode == 1: # Hold vectors while new motion passes through the block
            refresh = moving & ((self.rng.random(speed.shape)<.12) | (self.echo[:,:,0]==0))
            self.echo[refresh] = flow[refresh]
            self.echo *= .979
            flow = self.echo
        elif fx.mode == 2:
            flow[:,:,0] *= .35
            flow[:,:,1] = -self.activity*self.weight*1.6 - abs(flow[:,:,1])*.48
        amount = fx.gain*.01*self.scale
        displacement = np.rint(np.clip(flow*amount,-self.w*.14,self.w*.14)).astype(np.int16)
        addresses = cv.add(self.base,cv.resize(displacement,(self.w,self.h),interpolation=cv.INTER_NEAREST))
        warped = cv.remap(self.memory,addresses,None,cv.INTER_NEAREST,borderMode=cv.BORDER_REFLECT101)
        # Sparse clean intra blocks, plus a small residual to bring back detail.
        # At 100% persistence the frame can be carried indefinitely.
        decay = (100-fx.persistence)*.01
        restore = self.rng.random(speed.shape) < decay**1.65*(1-self.activity*.78)
        mask = cv.resize(restore.astype('uint8'),(self.w,self.h),interpolation=cv.INTER_NEAREST)
        cv.copyTo(frame,mask,warped)
        residual = decay**2*.42
        if residual:
            cv.addWeighted(warped,1-residual,frame,residual,0,dst=warped)
        self.memory = warped
        return self.compose(frame,fx)

    def compose(self,frame,fx):
        result = self.memory
        if fx.split:
            b,g,r = cv.split(result)
            result = cv.merge((np.roll(b,-fx.split,axis=1),g,np.roll(r,fx.split,axis=1)))
        if fx.mix < 100:
            result = cv.addWeighted(result,fx.mix/100,frame,1-fx.mix/100,0)
        self.last_output = result
        return result

class Signal:
    """Animated three-plane scene for testing without a webcam."""
    def __init__(self,size):
        self.w,self.h = size
        path = Path(__file__).parent / 'assets'
        def layer(file):
            a = cv.imread(str(path/(file+'.png')))
            b = cv.resize(a,size,interpolation=cv.INTER_AREA)
            return cv.copyMakeBorder(b,0,0,self.w//6,self.w//6,cv.BORDER_REFLECT101)
        self.sky,self.sun,self.terrain = map(layer,('sky','sun','range'))
        self.mask = cv.cvtColor(self.terrain,cv.COLOR_BGR2GRAY)
        self.scale = self.w/1920

    def render(self,t):
        w,h,k = self.w,self.h,self.scale
        x = w//6+int(35*k*sin(.62*t))
        result = self.sky[:,x:x+w].copy()
        x = w//6+int(k*(174*sin(.91*t)+38*cos(t*2.7)))
        y = int(k*72*sin(1.43*t))
        disc = self.sun[:,x:x+w].copy()
        for i in range(19):
            start = int(k*(236+(i*419+t*50)%518))
            end = start+1+int(k*(i%6)**2)
            offset = int(k*61*sin(t*5+i)*cos(t*2-i))
            disc[start:end] = self.sun[start:end,x+offset:x+offset+w]
        dst = result[max(0,y):min(h,h+y)]
        src = disc[max(0,-y):min(h,h-y)]
        cv.copyTo(src,cv.cvtColor(src,cv.COLOR_BGR2GRAY),dst)
        x = w//6+int(k*(150*sin(.66*t)+32*sin(t*1.8)))
        cv.copyTo(self.terrain[:,x:x+w],self.mask[:,x:x+w],result)
        return result
