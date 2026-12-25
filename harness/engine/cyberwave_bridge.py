"""Producer-side adapter for Cyberwave CapturedVideoFrame. Local RGB only.
Use a distinct Source per camera and keep it for the lifetime of that stream.
Only a fixed, approved rig may generate decisions. Recalibrate for any new scene.
"""
from math import isfinite
import numpy as np
from PIL import Image
from recorder import seal

class Source:
    def __init__(self,view,key,*,calibrated=False):
        if view not in ('desk','side'):raise ValueError('unknown view')
        self.view,self.key,self.calibrated=view,key,calibrated
        self.last_id=-1
        self.last_time=-1
    def ingest(self,sample,request):
        if not self.calibrated or sample is None:return None
        try:
            i,t,wall=sample.acquisition_id,sample.capture_monotonic,sample.capture_wall_time
            image=sample.image
            if (type(i) is not int or i<=self.last_id or not isfinite(t) or t<=self.last_time
                or t<0 or not isfinite(wall) or wall<=0 or image.shape!=(480,720,3)
                or image.dtype!=np.uint8):return None
            self.last_id,self.last_time=i,t
            if t*1000<=request.release_ms:return None
            return seal(Image.fromarray(image),self.view,request,t*1000,self.key)
        except (AttributeError,ValueError,TypeError):
            return None
