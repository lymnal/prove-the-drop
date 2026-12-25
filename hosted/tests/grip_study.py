"""20 grips with placed joints, 6 with motor-driven joints, on the exported scene. Placed joints never lift the block."""
import sys; from pathlib import Path; H=Path(__file__).resolve().parents[1]; sys.path[:0]=[str(H),str(H/'tests'),str(H.parent/'study')]
import json, numpy as np, itertools
from concurrent.futures import ProcessPoolExecutor
def job(a):
    placed,shut,rate,close_s,lift_s=a
    import exported, kin, mujoco as mj
    s=exported.station(); m=s.model; d=mj.MjData(m); M=json.load(open(H/'motion.json')); P=M['poses']
    q=[m.joint(n).qposadr[0] for n in kin.NAMES]; v=[m.joint(n).dofadr[0] for n in kin.NAMES]; u=[m.actuator(n).id for n in kin.NAMES]
    d.qpos[q]=[*P['grasp'],.55]; d.ctrl[u]=d.qpos[q]
    def hold(t):
        e=d.time+t
        while d.time<e-1e-9: mj.mj_step(m,d)
    def move(p0,p1,sec):
        n=max(1,round(sec*rate))
        for i in range(1,n+1):
            f=i/n; f=f*f*(3-2*f); t=np.array(p0)+f*(np.array(p1)-np.array(p0)); d.ctrl[u]=t
            if placed: d.qpos[q]=t; d.qvel[v]=0
            hold(1/rate)
        hold(.6)
    hold(.5); g=P['grasp']; z=lambda:round(1000*d.body('block').xpos[2],1); z0=z()
    move([*g,.55],[*g,shut],close_s); jaw=round(float(d.qpos[q[5]]),3); xg=(1000*d.body('block').xpos[:2]).round(1)
    move([*g,shut],[*P['small'],shut],lift_s); hold(2); z1=z()
    move([*P['small'],shut],[*g,shut],lift_s); z2=z(); xe=(1000*d.body('block').xpos[:2]).round(1)
    return dict(placed=placed,shut=shut,rate=rate,close=close_s,lift_s=lift_s,jaw=jaw,lift=round(z1-z0,1),back=round(z2-z0,1),shift=float(np.linalg.norm(xe-xg).round(1)))
if __name__=='__main__':
    J=[(True,s,r,c,l) for s in (.10,.095,.085,.06,-.12) for r,c,l in ((20,1.,1.2),(20,2.,3.),(20,2.,8.),(50,2.,3.))]+[(False,s,20,1.,1.2) for s in (.10,.095,.085,.06,0.,-.12)]
    with ProcessPoolExecutor(8) as ex:
        for r in ex.map(job,J): print(r)
