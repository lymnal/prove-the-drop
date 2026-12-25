"""Compare all five clip trajectories with the original six numbered URDF joints.
This is a forward-kinematics test only. No network, actuator commands or scene writes.
"""
import numpy as np
import json,hashlib
import catalog_arm as ca
from catalog_arm import mj, ROOT

def verify():
    raw,_=ca.source()
    adapted=ca.model('pads')
    r=mj.MjData(raw)
    a=mj.MjData(adapted)
    mj.mj_forward(raw,r)
    mj.mj_forward(adapted,a)
    R=a.body('base').xmat.reshape(3,3) @ r.body('base').xmat.reshape(3,3).T
    t=a.body('base').xpos - R @ r.body('base').xpos
    directory=ROOT/'catalog_motion'
    manifest=json.loads((directory/'manifest.json').read_text())
    if set(manifest)!={n+'.json' for n in ('5_return','182_return','182_blind','222_return','222_blind')}:
        raise ValueError('Unexpected trajectory list')
    errors=[]
    angles=[]
    counts={}
    for name,sha in manifest.items():
        d=(directory/name).read_bytes()
        if hashlib.sha256(d).hexdigest()!=sha:raise ValueError('Clip changed')
        clip=json.loads(d)
        if clip['unit']!='radian' or clip['columns']!=['t_s',*ca.NAMES]:raise ValueError('Invalid pose format')
        counts[name]=len(clip['trajectory'])
        for k,row in enumerate(clip['trajectory']):
            if len(row)!=7 or not np.all(np.isfinite(row)) or abs(row[0]-.05*k)>1e-8:raise ValueError('Bad pose')
            for j,(angle,n) in enumerate(zip(row[1:],ca.NAMES),1):
                key=str(j)
                lo,hi=raw.joint(key).range
                if not lo<=angle<=hi:raise ValueError(f'Outside original limits at {name}/{k}/{key}')
                r.joint(key).qpos[0]=angle
                a.joint(n).qpos[0]=angle
            mj.mj_forward(raw,r)
            mj.mj_forward(adapted,a)
            for body in ['shoulder','upper_arm','lower_arm','wrist','gripper','jaw']:
                dxyz=R @ r.body(body).xpos+t-a.body(body).xpos
                diff=(R @ r.body(body).xmat.reshape(3,3)).T @ a.body(body).xmat.reshape(3,3)
                angle=np.arccos(np.clip((np.trace(diff)-1)/2,-1.,1.))
                errors.append(np.linalg.norm(dxyz)*1000)
                angles.append(np.degrees(angle))
    if max(errors)>.05 or max(angles)>.02:raise ValueError('Pose mismatch after rigid registration')
    return dict(hosted=False,comparison='Original public URDF vs adapted arm after rigid base registration. Kinematics only.',
                pose_count=sum(counts.values()),body_comparisons=len(errors),frames=counts,translation_m=t.tolist(),
                rotation=R.tolist(),max_position_mm=float(max(errors)),max_orientation_deg=float(max(angles)),
                numbered_joints={str(k):n for k,n in enumerate(ca.NAMES,1)})
if __name__=='__main__':print(json.dumps(verify(),indent=2))
