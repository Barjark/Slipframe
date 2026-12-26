import unittest
import numpy as np
from engine import Effect, Mosher, PRESETS, Signal
from pipeline import fit
from shortcuts import keycode

class Tests(unittest.TestCase):
    def setUp(self):
        self.size=(640,360)
        self.m=Mosher(self.size)
        self.m.rng=np.random.default_rng(42)
        self.frame=np.random.default_rng(0).integers(0,255,(360,640,3),dtype=np.uint8)

    def test_manual_clear_and_resume(self):
        for fx in PRESETS.values():
            self.assertIs(self.m.process(self.frame,fx,True),self.frame)
            shifted=np.roll(self.frame,6,axis=1)
            self.m.process(shifted,fx,True)
            released=self.m.process(shifted,fx,False)
            self.assertIsNotNone(self.m.recovery)
            self.assertIs(self.m.process(shifted,fx,True),released)
            self.assertIsNone(self.m.recovery)
            self.m.reset()
            self.assertIs(self.m.process(shifted,fx,False),shifted)
            self.assertIsNone(self.m.memory)

    def stripe_scene(self):
        # The clean input has a trackable texture. Only the mosh history has
        # a bright stripe, so it cannot reappear elsewhere via a reveal mask.
        import cv2 as cv
        rng=np.random.default_rng(42)
        tex=rng.integers(30,170,(360,640),np.uint8)
        live=cv.cvtColor(cv.GaussianBlur(tex,(5,5),0),cv.COLOR_GRAY2BGR)
        old=live.copy()
        old[75:300,130:200]+=70
        fx=Effect(gain=0,persistence=100)
        self.m.process(old,fx,True)
        self.m.process(live,fx,True)
        return live,fx

    def test_old_pixels_travel_with_motion(self):
        live,fx=self.stripe_scene()
        for i in range(1,21):
            camera=np.roll(live,i*6,axis=1)
            result=self.m.process(camera,fx,False)
        diff=np.abs(result.astype(float)-camera)
        self.assertLess(diff[100:240,145:185].mean(),8)
        self.assertGreater(diff[100:240,265:305].mean(),40)

    def test_hand_pass_recovers_background(self):
        live,fx=self.stripe_scene()
        hand=np.random.default_rng(42).integers(185,235,(250,94,1),np.uint8)
        still=self.m.process(live,fx,False)
        self.assertGreater(still[110:240,145:185].mean()-live[110:240,145:185].mean(),45)
        for x in range(24,375,14):
            camera=live.copy()
            camera[50:300,x:x+94]=hand
            result=self.m.process(camera,fx,False)
        delta=np.abs(result.astype(float)-camera)
        self.assertLess(delta[110:240,145:185].mean(),10)

    def test_clean_stop_skips_codec(self):
        self.m.process(self.frame,Effect(),True)
        self.assertIs(self.m.process(self.frame,Effect(),False),self.frame)
        self.assertIsNone(self.m.recovery)

    def test_recovery_formats(self):
        for w,h,fps in [(640,360,24),(960,540,30),(1280,720,30),(1920,1080,60)]:
            m=Mosher((w,h),fps)
            a=np.full((h,w,3),90,np.uint8)
            b=np.full_like(a,160)
            fx=Effect(gain=0,persistence=100)
            m.process(a,fx,True)
            m.process(b,fx,True)
            out=m.process(b,fx,False)
            self.assertEqual(out.shape,a.shape)
            self.assertLess(np.abs(out.astype('f')-a).mean(),4)
            self.assertIsNotNone(m.recovery)

    def test_limits(self):
        for block in (4,13,64):
            for mode in range(3):
                fx=Effect(mode,400,block,100,100,32,0)
                for i in range(3):
                    a=np.roll(self.frame,i,axis=1)
                    self.assertTrue(np.array_equal(a,self.m.process(a,fx,True)))

    def test_letterbox(self):
        fitted=fit(np.ones((720,480,3),np.uint8),self.size)
        self.assertEqual(fitted.shape,(360,640,3))
        self.assertFalse(fitted[:,0].any())
        self.assertTrue(fitted[:,320].all())

    def test_signal(self):
        s=Signal(self.size)
        self.assertFalse(np.array_equal(s.render(0),s.render(1)))

    def test_keys(self):
        self.assertEqual(keycode("F8"),(0x4000,119))
        self.assertEqual(keycode("Ctrl+Shift+M"),(0x4006,77))
        self.assertIsNone(keycode(""))
        for s in ["F12","Q","Shift+G"]:
            with self.assertRaises(ValueError):
                keycode(s)
if __name__=="__main__":
    unittest.main()
