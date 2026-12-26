"""Optional local loopback test. Only generated color bars are sent."""
import time
from unittest.mock import patch
import numpy as np
import pyvirtualcam
from pipeline import output_name, Capture, Source

def check():
    source=Source("camera",output_name())
    a=np.zeros((720,1280,3),'uint8')
    a[:,:640]=[7,61,249]
    a[:,640:]=[197,140,11]
    with pyvirtualcam.Camera(width=1280,height=720,fps=30,backend='obs',fmt=pyvirtualcam.PixelFormat.BGR) as cam:
        # Only the test can intentionally select our output as the input.
        with patch("pipeline.cameras",return_value=[source]):
            cam.send(a)
            receiver=Capture(source,(1280,720),30)
            try:
                for i in range(330):
                    cam.send(a)
                    time.sleep(.033)
                    if receiver.error:
                        raise RuntimeError(receiver.error)
                    if receiver.latest is None:
                        continue
                    b=receiver.latest[1]
                    if np.allclose(b[130,100],a[130,100],atol=6) and np.allclose(b[130,-100],a[130,-100],atol=6):
                        print("Verified",output_name(),b.shape,"left",b[130,100],"right",b[130,-100])
                        break
                else:
                    raise RuntimeError("Color bars did not reach the DirectShow receiver")
            finally:
                receiver.stop_event.set()
                receiver.join(1)
if __name__=='__main__':
    check()
