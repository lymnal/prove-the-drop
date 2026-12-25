"""Replay measured joint motion into an existing Cyberwave Playground SO-101 only.
No object/physics claims. Never starts a server simulation or creates a twin.
"""
import argparse,math,time,json,os,hashlib
from uuid import UUID
from pathlib import Path
ROOT=Path(__file__).resolve().parent
NAMES=('shoulder_pan','shoulder_lift','elbow_flex','wrist_flex','wrist_roll','gripper')
BOUNDS=((-1.91,1.91),(-1.74,1.74),(-1.68,1.68),(-1.65,1.65),(-2.74,2.74),(-.17,1.74))
def check_pose(pose):
    if set(pose)!=set(NAMES):raise ValueError('Unexpected joint map')
    if not all(type(pose[k]) in (int,float) and math.isfinite(pose[k]) and lo<=pose[k]<=hi for k,(lo,hi) in zip(NAMES,BOUNDS)):
        raise ValueError('Invalid joint angle')
def load(trial):
    if trial not in (5,17):raise ValueError('Invalid trial')
    p=ROOT/f'motion_{trial}.json'
    if hashlib.sha256(p.read_bytes()).hexdigest()!=json.loads((ROOT/'trajectories.sha256.json').read_text())[p.name]:
        raise ValueError('Trajectory changed')
    doc=json.loads(p.read_text())
    if doc['unit']!='radian' or doc['columns']!=['t_s',*NAMES]:raise ValueError('Wrong trajectory schema')
    plan=[]
    for row in doc['trajectory']:
        if len(row)!=7 or not math.isfinite(row[0]) or (plan and row[0]<=plan[-1][0]):raise ValueError('Invalid time')
        pos=dict(zip(NAMES,row[1:]))
        check_pose(pos)
        plan.append((row[0],pos))
    if not 2<=len(plan)<=250 or plan[-1][0]>12:raise ValueError('Unexpected duration')
    return plan
def read(view):
    value={k:float(view[k]) for k in NAMES}
    check_pose(value)
    return value
def run(cw,environment,twin,trial,pause=time.sleep):
    env,tid=str(UUID(environment)),str(UUID(twin))
    plan=load(trial)
    arm=cw.twin(twin_id=tid,environment_id=env)
    if str(arm.uuid)!=tid or str(arm.environment_id)!=env:raise ValueError('Unexpected twin or environment')
    cw.affect('playground',environment_id=env)
    def gated():
        if cw.config.runtime_mode!='simulation' or str(arm.environment_id)!=env or str(arm.uuid)!=tid:
            raise RuntimeError('Unexpected routing')
    gated()
    if set(arm.joints.list())!=set(NAMES):raise ValueError('Requires six verified SO-101 joint names')
    view=arm.joints.get(what_joints=list(NAMES),timeout=5)
    try:
        start=read(view)
        messages=0
        def send(pose,delay):
            nonlocal messages
            gated()
            check_pose(pose)
            arm.joints.set(pose,degrees=False)
            messages+=1
            pause(delay)
        def interpolate(a,b):
            count=max(1,math.ceil(max(abs(a[k]-b[k]) for k in NAMES)/.065))
            for i in range(1,count+1):send({k:a[k]+(b[k]-a[k])*i/count for k in NAMES},.065)
        interpolate(start,plan[0][1])
        sampled=plan[::3]
        if sampled[-1]!=plan[-1]:sampled.append(plan[-1])
        for (t0,_),(t1,pose) in zip(sampled,sampled[1:]):send(pose,t1-t0)
        pause(.35)
        end=read(view)
        error=max(abs(end[k]-plan[-1][1][k]) for k in NAMES)
        interpolate(end,start)
        pause(.35)
        back=read(view)
        restored=max(abs(back[k]-start[k]) for k in NAMES)
        return dict(profile='playground',trial=trial,commands=messages,
            max_end_error_rad=error,max_restore_error_rad=restored,
            endpoint_within_2deg=error<math.radians(2),restore_within_2deg=restored<math.radians(2),
            task_verdict='unverified',note='Reported joint positions only. No camera or contact proof.')
    finally:
        if hasattr(view,'stop'):view.stop()
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--trial',type=int,choices=(5,17),default=5)
    p.add_argument('--preview',action='store_true',help='Contact existing Cyberwave Playground with environment-configured IDs')
    a=p.parse_args()
    plan=load(a.trial)
    if not a.preview:
        print(json.dumps(dict(mode='offline',frames=len(plan),seconds=plan[-1][0],trial=a.trial,task_verdict='unverified')))
        return
    from cyberwave import Cyberwave
    if not os.environ.get('CYBERWAVE_API_KEY'):raise SystemExit('Missing local Cyberwave SDK credentials')
    env=str(UUID(os.environ['CYBERWAVE_ENVIRONMENT_ID']))
    twin=str(UUID(os.environ['CYBERWAVE_TWIN_ID']))
    cw=Cyberwave(environment_id=env)
    try:
        report=run(cw,env,twin,a.trial)
        print(json.dumps(report,indent=2))
        if not (report['endpoint_within_2deg'] and report['restore_within_2deg']):raise SystemExit(2)
    finally:cw.disconnect()
if __name__=='__main__':main()
