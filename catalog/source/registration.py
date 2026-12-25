"""Recover small integer camera translations using a tray corner, not the object."""
from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import Image,ImageFilter
@lru_cache
def patch(view,radius=0):
    with Image.open(Path(__file__).parent/'calibration'/(view+'.png')) as im:
        return np.asarray(im.filter(ImageFilter.GaussianBlur(radius)),dtype=np.float32)
def align(im,view):
    a=np.asarray(im)
    x,y=(344,441) if view=='std' else (148,288)
    ref=patch(view)
    crop=a[y-28:y+28,x-28:x+28].astype(np.float32)
    # Search within +/-16 pixels. Fit exposure over the stationary corner.
    z=np.lib.stride_tricks.sliding_window_view(crop,(24,24),axis=(0,1)).transpose(0,1,3,4,2)
    gain=(z*ref).sum((2,3,4))/(ref*ref).sum()
    err=np.abs(z-ref*gain[:,:,None,None,None]).mean((2,3,4))
    i,j=np.unravel_index(err.argmin(),err.shape)
    k=float(gain[i,j])
    if err[i,j]>5:
        ref=patch(view,1.5)
        gain=(z*ref).sum((2,3,4))/(ref*ref).sum()
        err=np.abs(z-ref*gain[:,:,None,None,None]).mean((2,3,4))
        i,j=np.unravel_index(err.argmin(),err.shape)
        k=float(gain[i,j])
    if not .62<k<1.22 or err[i,j]>5:return None
    out=im.transform(im.size,Image.Transform.AFFINE,(1,0,int(j)-16,0,1,int(i)-16))
    return out.point([max(0,min(255,round(v/k))) for v in range(256)]*3)
