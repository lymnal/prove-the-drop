"""Offline by default. Optional arm motion only in an existing Cyberwave Playground simulation."""
import argparse,hashlib,json,time,os
from pathlib import Path
from uuid import UUID
from playground import NAMES,check_pose,read
ROOT=Path(__file__).resolve().parent/'motions'
CLIPS={'released':'5_return','review':'182_return','blind':'182_blind','limit':'222_return','breakaway':'222_blind'}
def load(name):
    path=ROOT/(CLIPS[name]+'.json')
    content=path.read_bytes()
    if hashlib.sha256(content).hexdigest()!=json.loads((ROOT/'manifest.json').read_text())[path.name]:raise ValueError('Motion file changed')
    data=json.loads(content)
    if data['unit']!='radian' or data['columns']!=['t_s',*NAMES]:raise ValueError('Unexpected trajectory format')
    frames=[]
    for i,row in enumerate(data['trajectory']):
        if len(row)!=7 or abs(row[0]-i*.05)>1e-6:raise ValueError('Bad timing')
        pose=dict(zip(NAMES,row[1:]))
        check_pose(pose)
        frames.append(pose)
    if not 2<=len(frames)<=80:raise ValueError('Unexpected motion duration')
    return frames
def run(cw,environment,twin,name,pause=time.sleep):
    e,t=str(UUID(environment)),str(UUID(twin))
    frames=load(name)
    cw.affect('playground',environment_id=e)
    if cw.config.runtime_mode!='simulation':raise RuntimeError('Simulation routing required')
    arm=cw.twin(twin_id=t,environment_id=e)
    def guard():
        if cw.config.runtime_mode!='simulation' or str(arm.uuid)!=t or str(arm.environment_id)!=e:
            raise RuntimeError('Unexpected target. Stopping preview.')
    guard()
    if set(arm.joints.list())!=set(NAMES):raise ValueError('SO-101 joints required')
    view=arm.joints.get(what_joints=list(NAMES),timeout=5)
    def send(pos):
        guard()
        check_pose(pos)
        arm.joints.set(pos,degrees=False)
        pause(.10)
    def move(a,b):
        import math
        steps=max(1,math.ceil(max(abs(a[j]-b[j]) for j in NAMES)/.05))
        for i in range(1,steps):send({j:a[j]+(b[j]-a[j])*i/steps for j in NAMES})
        send(b)
    try:
        start=read(view)
        move(start,frames[0])
        pause(.5)
        for pos in frames:send(pos)
        pause(.5)
        end=read(view)
        move(end,start)
        pause(.5)
        restored=read(view)
        return dict(clip=name,mode='Playground joint preview',release_verified=False,
            endpoint_error_rad=max(abs(end[j]-frames[-1][j]) for j in NAMES),
            restore_error_rad=max(abs(restored[j]-start[j]) for j in NAMES))
    finally:
        if hasattr(view,'stop'):view.stop()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('clip',choices=list(CLIPS),default='review',nargs='?')
    p.add_argument('--playground',action='store_true',help='Explicit opt-in. Use an isolated simulation-only SO-101, never a paired device.')
    args=p.parse_args()
    frames=load(args.clip)
    print('Validated',len(frames),'arm poses for',args.clip)
    if not args.playground:
        print('Offline. No connection requested.')
        return
    required=['CYBERWAVE_ENVIRONMENT_ID','CYBERWAVE_TWIN_ID','CYBERWAVE_API_KEY']
    if not all(os.getenv(k) for k in required):p.error('Set the local SDK environment variables. Keep credentials out of this folder.')
    env,tid=[str(UUID(os.environ[k])) for k in required[:2]]
    from cyberwave import Cyberwave
    cw=Cyberwave(environment_id=env)
    try:
        result=run(cw,env,tid,args.clip)
        print(json.dumps(result,indent=2))
        if max(result['endpoint_error_rad'],result['restore_error_rad'])>.035:raise SystemExit('Review reported arm pose in Playground.')
    finally:cw.disconnect()
if __name__=='__main__':main()
