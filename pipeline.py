"""Input, frame pacing and virtual camera. The GUI only samples the latest preview."""
from dataclasses import dataclass
from threading import Event, Thread
from time import perf_counter as clock
import winreg
import av
import cv2 as cv
import pyvirtualcam
from cv2_enumerate_cameras import enumerate_cameras
from PySide6.QtCore import QThread, Signal as Notify
from engine import Signal, Mosher, Effect

def output_name():
    path = (r"SOFTWARE\Classes\CLSID\{860BB310-5D01-11d0-BD3B-00A0C911CE86}"
            r"\Instance\{A3FCE0F5-3493-419F-958A-ABA1250EC20B}")
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,path) as key:
            return winreg.QueryValueEx(key,"FriendlyName")[0]
    except OSError:
        return "OBS Virtual Camera"

@dataclass(frozen=True)
class Source:
    kind: str = 'demo'
    name: str = 'Demo signal'
    path: str = ''
    index: int = -1
    backend: int = cv.CAP_DSHOW

def cameras():
    devices = []
    for backend in [cv.CAP_DSHOW,cv.CAP_MSMF]:
        try:
            for c in enumerate_cameras(backend):
                if c.name in (output_name(),"OBS Virtual Camera"):
                    continue
                if backend == cv.CAP_MSMF and any(x.name==c.name for x in devices):
                    continue
                devices.append(Source('camera',c.name,c.path or '',c.index,backend))
        except (RuntimeError,OSError):
            continue
    return sorted(devices,key=lambda d:not bool(d.path))

def fit(frame,size):
    w,h = size
    ih,iw = frame.shape[:2]
    if (iw,ih)==size:
        return frame
    scale = min(w/iw,h/ih)
    nw,nh = round(iw*scale),round(ih*scale)
    small = cv.resize(frame,(nw,nh))
    y,x=(h-nh)//2,(w-nw)//2
    return cv.copyMakeBorder(small,y,h-nh-y,x,w-nw-x,cv.BORDER_CONSTANT)

class Capture(Thread):
    """Keep reading the driver while the effect or preview is busy."""
    def __init__(self,source,size,fps):
        super().__init__(daemon=True)
        self.source,self.size,self.fps = source,size,fps
        self.stop_event = Event()
        self.latest = None
        self.error = ''
        self.start()

    def run(self):
        cap = None
        try:
            src = self.source
            devices = cameras()
            if src not in devices:
                raise RuntimeError("The camera list changed. Refresh inputs and select the camera again.")
            if src.backend == cv.CAP_DSHOW and sum(c.name==src.name for c in devices)==1:
                # DirectShow drivers can expose only a subset of canvas formats.
                # Negotiate exact size first, then let the driver choose.
                w,h=self.size
                for opts in (dict(video_size=f"{w}x{h}",framerate=str(self.fps)),
                             dict(video_size=f"{w}x{h}"),{}):
                    if self.stop_event.is_set():
                        return
                    try:
                        with av.open("video="+src.name,format="dshow",options=opts) as video:
                            for sample in video.decode(video=0):
                                if self.stop_event.is_set():
                                    return
                                self.latest=(clock(),sample.to_ndarray(format="bgr24"))
                    except (av.error.FFmpegError,ValueError):
                        if self.latest is None:
                            continue
                    raise RuntimeError("Camera disconnected. Select the input again to reconnect.")
            if self.stop_event.is_set():
                return
            cap = cv.VideoCapture(src.index,src.backend)
            if not cap.isOpened():
                raise RuntimeError("Could not open this camera. Close other camera apps or choose another input.")
            cap.set(cv.CAP_PROP_FRAME_WIDTH,self.size[0])
            cap.set(cv.CAP_PROP_FRAME_HEIGHT,self.size[1])
            cap.set(cv.CAP_PROP_FPS,self.fps)
            misses=0
            while not self.stop_event.is_set():
                ok,frame = cap.read()
                if not ok:
                    misses+=1
                    if misses>=12:
                        raise RuntimeError("No camera frames. Check the connection and Windows camera permissions.")
                    self.stop_event.wait(.04)
                    continue
                misses=0
                self.latest = (clock(),frame)
                self.stop_event.wait(.001)
        except Exception as e:
            self.error = str(e)
        finally:
            if cap is not None:
                cap.release()

class FileInput:
    def __init__(self,path):
        self.cap = cv.VideoCapture(path,cv.CAP_FFMPEG)
        if not self.cap.isOpened():
            raise RuntimeError('Cannot decode this file. Try an MP4, MOV or WebM video.')
        self.rate = min(240,max(1,self.cap.get(cv.CAP_PROP_FPS) or 30))
        self.idx = -1
        self.frame = None

    def read(self,t):
        target = int(t*self.rate)
        self.idx = max(self.idx,target-5)
        while self.idx<target:
            ok,frame = self.cap.read()
            if not ok:
                self.cap.set(cv.CAP_PROP_POS_FRAMES,0)
                ok,frame = self.cap.read()
                if not ok:
                    raise RuntimeError('Video playback failed.')
            self.idx+=1
            self.frame=frame
        return self.frame

@dataclass(frozen=True)
class Input:
    source: Source = Source()
    size: tuple = (1280,720)
    fps: int = 30
    revision: int = 0

class Pipeline(QThread):
    inputError = Notify(object,str)
    outputError = Notify(str)
    def __init__(self):
        super().__init__()
        self.config = Input()
        self.fx = Effect()
        self.enabled = self.freeze = self.mirror = self.broadcast = False
        self.clear = 0
        self.finished_event = Event()
        self.preview = None
        self.sending = self.recovering = False
        self.stats = (0,0)

    def shutdown(self):
        self.finished_event.set()
        self.wait()

    def run(self):
        while not self.finished_event.is_set():
            config = self.config
            try:
                self.stream(config)
            except Exception as e:
                if config==self.config:
                    self.broadcast = False
                    self.inputError.emit(config,str(e))
                    while self.config==config and not self.finished_event.wait(.08):
                        pass

    def stream(self,config):
        size,fps,src = config.size,config.fps,config.source
        self.preview = None
        self.stats = (0,0)
        camera = clip = output = None
        try:
            if src.kind=='camera':
                camera = Capture(src,size,fps)
            elif src.kind=='file':
                clip = FileInput(src.path)
            else:
                scene = Signal(size)
            mosher = Mosher(size,fps)
            last_clear = self.clear
            mirror = self.mirror
            start = deadline = period = clock()
            last = processed = None
            last_enabled = None
            count = elapsed = 0
            while self.config==config and not self.finished_event.is_set():
                now = clock()
                if output and not self.broadcast:
                    self.sending = False
                    output.close()
                    output = None
                if camera:
                    data = camera.latest
                    if camera.error:
                        raise RuntimeError(camera.error)
                    if data is None or now-data[0]>4:
                        if now-(data[0] if data else start)>(4 if data else 12):
                            raise RuntimeError("Camera timed out. Check the connection and try again.")
                        self.finished_event.wait(.005)
                        continue
                    frame = data[1]
                elif clip:
                    frame = clip.read(now-start)
                else:
                    frame = scene.render(now-start)
                stamp = clock()
                if self.clear != last_clear or self.mirror!=mirror:
                    last_clear,mirror = self.clear,self.mirror
                    mosher.reset()
                    last = None
                if processed is None or not self.freeze:
                    enabled = self.enabled
                    if last is not frame or enabled!=last_enabled:
                        last = frame
                        last_enabled = enabled
                        raw = fit(frame,size)
                        if mirror:
                            raw = cv.flip(raw,1)
                        processed = mosher.process(raw,self.fx,enabled)
                        self.recovering = mosher.recovery is not None
                        self.preview = processed
                if self.broadcast:
                    try:
                        if output is None:
                            output = pyvirtualcam.Camera(width=size[0],height=size[1],fps=fps,
                                fmt=pyvirtualcam.PixelFormat.BGR,backend='obs')
                        output.send(processed)
                        self.sending = True
                    except Exception as e:
                        self.broadcast = self.sending = False
                        self.outputError.emit(str(e))
                end = clock()
                elapsed += end-stamp
                count+=1
                if end-period>=.6:
                    self.stats = count/(end-period),1000*elapsed/count
                    count = elapsed = 0
                    period=end
                deadline = max(deadline+1/fps,end)
                self.finished_event.wait(max(0,deadline-clock()))
        finally:
            self.sending = self.recovering = False
            if output:
                output.close()
            if clip:
                clip.cap.release()
            if camera:
                camera.stop_event.set()
                camera.join(.7)
