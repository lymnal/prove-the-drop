import sys; sys.path[:0]=['.','tests','../study']
import json, numpy as np, exported, kin, mujoco as mj
def run(place, lat=.0):
    s=exported.station(); m=s.model; d=mj.MjData(m)
    q=[m.joint(n).qposadr[0] for n in kin.NAMES]; v=[m.joint(n).dofadr[0] for n in kin.NAMES]; u=[m.actuator(n).id for n in kin.NAMES]
    C=[json.loads(l) for l in open('evidence/trial/commands.jsonl')]; t0=C[0]['tx']; ev=[(c['tx']-t0+lat,[c['sent'][n] for n in kin.NAMES]) for c in C]
    out=[]; k=0
    while d.time<57:
        while k<len(ev) and ev[k][0]<=d.time:
            d.ctrl[u]=ev[k][1]
            if place: d.qpos[q]=ev[k][1]; d.qvel[v]=0
            k+=1
        mj.mj_step(m,d)
        if len(out)<=d.time/.5: out.append((d.time,d.qpos[q[5]],1000*d.body('block').xpos.copy()))
    return out
B=[json.loads(l) for l in open('evidence/trial/block.jsonl')]; J=[json.loads(l) for l in open('evidence/trial/joints.jsonl')]; C0=json.loads(open('evidence/trial/commands.jsonl').readline())['tx']
bt=np.array([b['message']['timestamp']-C0 for b in B])
A,P=run(False),run(True)
for a,p in zip(A,P):
    if 8.5<a[0]<13.6 or 17.5<a[0]<21 :
        i=min(np.searchsorted(bt,a[0]),len(B)-1); b=B[i]['message']['position']; j=J[i]['message']['positions']['_6']
        print(f'{a[0]:5.1f} hosted jaw {j:+.3f} block',[round(1000*b[k]) for k in 'xyz'],f' placed jaw {p[1]:+.3f}',p[2].round(0),f' driven jaw {a[1]:+.3f}',a[2].round(0))
