"""Fixed rig, single object, simulation only. No ground truth or fault label in the policy."""
import numpy as np
from verifier import DESK,SIDE
from release_check import is_open
from pick_place import OPEN,CLOSED
from false_done import HOME,HOVER,RELEASE_Z
CENTERS={'red_tray':(.22,-.115),'green_tray':(.22,.115)}

def plan(result, angle, target):
    if result['retry']:
        return {'action':'open'}
    rgb=result['rgb']
    if (result['decision']!='miss' or rgb['reason']!='outside target footprint'
        or not is_open(angle) or not rgb.get('desk')):
        return None
    side=result.get('repick_side')
    if not side:
        return None
    p=rgb['desk']
    if not 700<=p['pixels']<=2000:
        return None
    pixel=np.array([p['x'],p['y']])
    other=next(t for t in CENTERS if t!=target)
    if (np.linalg.norm(pixel-DESK[other])<=8 and abs(side['x']-SIDE[other])<=20
        and abs(side['y']-241)<=10):
        return dict(action='other_tray',point=[*CENTERS[other],.024])
    # Inverse pinhole projection onto the calibrated pickup plane, 15 mm center height.
    x=np.array([.795,.605,0.])
    x/=np.linalg.norm(x)
    z=np.cross(x,[-.261,.343,.902])
    z/=np.linalg.norm(z)
    y=np.cross(z,x)
    f=240/np.tan(np.deg2rad(17))
    ray=(pixel[0]-359.5)*x+(239.5-pixel[1])*y-f*z
    eye=np.array([.64,-.62,.49])
    pos=eye+ray*((.015-eye[2])/ray[2])
    if (abs(pos[0]-.23)<.019 and abs(pos[1])<.024
        and abs(side['x']-(359.5+1180*pos[1]))<=14 and abs(side['y']-258)<=12):
        return dict(action='pickup',point=[float(pos[0]),float(pos[1]),.018])
    return None

def execute(env,action,target):
    if action['action']=='open':
        from experiment import recover
        return recover(env)
    point=action['point']
    dest=CENTERS[target]
    for pose,jaw,duration in [
        ([*point[:2],HOVER],OPEN,.85),(point,OPEN,.9),(point,CLOSED,.65),
        ([*point[:2],HOVER],CLOSED,.9),([*dest,HOVER],CLOSED,1.7),
        ([*dest,RELEASE_Z],CLOSED,.75),([*dest,RELEASE_Z],OPEN,.65),
        ([*dest,HOVER],OPEN,.75),(HOME,OPEN,1.)]:
        env._go(pose,jaw,duration)
    end=float(env.data.time)
    env.settle(1.5)
    return end
