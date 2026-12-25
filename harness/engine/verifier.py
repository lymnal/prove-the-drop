import numpy as np
def mask(im):
    r,g,b=np.asarray(im,dtype='int16').transpose(2,0,1)
    return ((b-r>55)&(b-g>35)&(b>100)) | ((r-g>60)&(g-b>17)&(r>115)&(g<175))
def measurement(im):
    m=mask(im)
    # Isolated flecks on the jaws can mimic the orange block.
    core=m[1:-1,1:-1] & m[:-2,1:-1] & m[2:,1:-1] & m[1:-1,:-2] & m[1:-1,2:]
    m=m & (np.pad(core,1) | np.pad(core,((0,2),(1,1))) | np.pad(core,((2,0),(1,1))) | np.pad(core,((1,1),(0,2))) | np.pad(core,((1,1),(2,0))))
    y,x=np.where(m)
    if len(x)<20:return None
    return tuple(round(float(v),1) for v in (len(y),np.median(x),np.median(y),np.percentile(x,5),np.percentile(x,95),np.percentile(y,3),np.percentile(y,97)))

from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
from PIL import Image

@dataclass(frozen=True)
class Frame:
    image: Image.Image
    view: str
    attempt: str
    captured_ms: int
    digest: str

def capture(image, view, attempt, when):
    """Recorder boundary. Hashes catch accidental changes, not a dishonest recorder."""
    return Frame(image,view,attempt,when,sha256(image.tobytes()).hexdigest())

def valid(frame, view, attempt, release, now):
    if frame is None or frame.image.mode!='RGB' or frame.image.size!=(720,480):
        return False
    times=(release,frame.captured_ms,now)
    return (all(type(t) in (int,float) and isfinite(t) for t in times)
            and bool(attempt) and frame.attempt==attempt and frame.view==view
            and release < frame.captured_ms <= now and now-frame.captured_ms<=250
            and sha256(frame.image.tobytes()).hexdigest()==frame.digest)

# These values apply only to the archived, fixed 720x480 SO-101 rig.
DESK={'red_tray':(332,378),'green_tray':(451,289)}
SIDE={'red_tray':225,'green_tray':495}

from registration import align

def locate(image,view="std"):
    image=align(image,view)
    if image is None:return None
    m=measurement(image)
    if m is None or not 150<=m[0]<=2600 or m[4]-m[3]>70 or m[6]-m[5]>65:
        return None
    return dict(zip(('pixels','x','y','left','right','top','bottom'),m))

def verify(target,attempt,release,now,desk,get_side):
    """Returns a decision, audit reason and measurements. No simulator state input."""
    info={'requested':0}
    def result(status,reason):
        return dict(info,decision=status,reason=reason)
    if target not in DESK or not valid(desk,'desk',attempt,release,now):
        return result('review','invalid desk evidence')
    p=info['desk']=locate(desk.image)
    if not p:return result('review','block obscured or ambiguous')
    x,y=DESK[target]
    if abs(p['x']-x)>35 or abs(p['y']-y)>29:
        return result('miss','outside target footprint')
    for n in range(2):
        info['requested']+=1
        s=get_side(n)
        if not valid(s,'side',attempt,release,now) or abs(s.captured_ms-desk.captured_ms)>80:continue
        b=info['side']=locate(s.image,"side")
        if not b:continue
        if abs(b['x']-SIDE[target])>51:
            return result('review','views disagree on tray')
        # The 3rd percentile of the block mask lies at row 231 on the tray.
        gap=info['gap_px']=round(231-b['top'],1)
        if gap>=7:return result('miss','block above resting height')
        if abs(gap)<=3 and abs(b['bottom']-251)<=3:
            return result('done','footprint and resting height agree')
        return result('review','uncertain height')
    return result('review','no usable side evidence')
