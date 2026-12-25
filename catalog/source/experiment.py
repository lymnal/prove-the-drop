"""Local-only, physical contact simulation with an independent RGB verification policy."""
from pathlib import Path
import json, hashlib, time, secrets, sys, argparse
import mujoco as mj
import numpy as np
from PIL import Image
from pick_place import SORT_SCENE, OPEN, JOINTS, touching
from hard_failures import HardEnv, PLAN
from false_done import TRAYS, HOVER, HOME
from camera import Cameras
from cyberwave_bridge import Source
from recorder import Session, begin
from verifier import DESK, locate
try:
    from cyberwave.sensor import CapturedVideoFrame
except ImportError:
    from sdk_frame import CapturedVideoFrame

HERE=Path(__file__).resolve().parent
def dump(path,obj):
    path.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
def protocol():
    rng=np.random.default_rng(2026121509)
    rows=[]
    for task in ('none','held_low','parked_low','wrong_tray','weak_grip','offcentre'):
        for target in ('red_tray','green_tray'):
            colors=['orange','blue']*5
            rng.shuffle(colors)
            for color in colors:
                rows.append(dict(kind=task,target=target,color=color,seed=int(rng.integers(10**6,10**9)),
                    offset=rng.uniform([-11,-16,-11],[11,16,11]).round(4).tolist()))
    rng.shuffle(rows)
    for i,item in enumerate(rows):
        item.update(id=i+1,interrupt=i%4==0)
    return rows
def freeze():
    dump(HERE/'design.json',protocol())
    files=['experiment.py','design.json','camera.py','raster.cpp','verifier.py','recorder.py','registration.py',
           'cyberwave_bridge.py','sdk_frame.py','pick_place.py','false_done.py','hard_failures.py']
    files+=sorted(str(p.relative_to(HERE)) for folder in ('model','calibration') for p in (HERE/folder).rglob('*') if p.is_file())
    dump(HERE/'frozen.json',{p:hashlib.sha256((HERE/p).read_bytes()).hexdigest() for p in files})
def validate():
    for p,h in json.loads((HERE/'frozen.json').read_text()).items():
        if hashlib.sha256((HERE/p).read_bytes()).hexdigest()!=h:raise ValueError('Frozen file changed: '+p)
def setup(m,row,cls=HardEnv):
    cmd={'id':0,'tray':row['target'],'offset':row['offset'],'text':'Place in the designated tray'}
    e=cls(m,cmd,row['kind'],np.random.default_rng(row['seed']))
    m.geom('block_geom').rgba[:]=[.96,.27,.17,1] if row['color']=='orange' else [.11,.42,.97,1]
    return e
def perform(e):
    for step in PLAN(e.command['tray']):
        if e.call(step)!='OK':raise RuntimeError(str(e.log))
    release=float(e.data.time)
    e.settle(1.5)
    return release
def recover(e):
    # Bounded, simulation only. Open once at the current commanded position and retreat.
    e._go(e._tool_point(),OPEN,.65)
    e._go([*e.xy,HOVER],OPEN,.75)
    e._go(HOME,OPEN,1.)
    end=float(e.data.time)
    e.settle(1.5)
    return end
def truth(e):
    ok=e.truth()
    b=e.data.body('block')
    tray=TRAYS[e.command['tray']]
    return dict(success=ok,center_m=b.xpos.round(6).tolist(),
        contact=touching(e.data,e.model.geom('block_geom').id,e.model.geom(tray+'_floor').id),
        speed_m_s=round(float(np.linalg.norm(e.data.joint('block_free').qvel[:3])),6))
def observe(e,camera,folder,prefix,release,interrupt):
    # One stream lifetime per reset. Epoch is illustrative. Time differences are MuJoCo time.
    key=secrets.token_bytes(32)
    req=begin(e.command['tray'],release*1000)
    streams={v:Source(v,key,calibrated=True) for v in ['desk','side']}
    def snap(view,seq):
        mj.mj_forward(e.model,e.data)
        t=float(e.data.time)
        img=camera.render(e.data,view)
        sample=CapturedVideoFrame(img,1800000000+t,t,seq)
        return streams[view].ingest(sample,req)
    desk=snap('desk',1)
    p=locate(desk[0].image)
    target=DESK[req.target]
    first='review' if p is None else ('done' if abs(p['x']-target[0])<=35 and abs(p['y']-target[1])<=29 else 'miss')
    # A dropped first response forces a *new* capture after 30 ms of physical evolution.
    t0=float(e.data.time)
    attempt=[]
    side=None
    if first=='done':
        if interrupt:
            attempt.append('dropped')
            e.settle(.030)
        side=snap('side',2 if interrupt else 1)
        attempt.append('captured')
    now=float(e.data.time)*1000
    def give(i):return None if i>=len(attempt) or attempt[i]=='dropped' else side
    result=Session(key).decide(req,desk,give,now)
    for tag,packet in [('desk',desk),('side',side)]:
        if packet:packet[0].image.save(folder/(prefix+'_'+tag+'.png'))
    return dict(decision=result['decision'],audit=result,desk_only=first,attempts=attempt,
                desk_s=round(t0,4),side_s=round(now/1000,4) if side else None,
                desk_sha256=desk[0].digest,side_sha256=side[0].digest if side else None)
def episode(row,m,cam,out):
    e=setup(m,row)
    r=perform(e)
    name=f"{row['id']:03d}"
    t0=truth(e)
    a=observe(e,cam,out,name,r,row['interrupt'])
    before=truth(e)
    b=None
    # The action selector only sees the authenticated camera decision and its reason.
    if a['decision']=='miss' and a['audit']['reason']=='block above resting height':
        release2=recover(e)
        b=observe(e,cam,out,name+'_retry',release2,False)
    after=truth(e)
    return dict(**row,returns=[x['returned'] for x in e.log],initial=t0,before=before,
                observation=a,recheck=b,after=after,final=(b or a)['decision'])
def summary(rows):
    good=lambda r:r['before']['success']
    policy=lambda r:r['observation']['decision']
    def summarize(decision,success=good):
        return dict(true_success=sum(success(r) for r in rows),
          false_approvals=sum(not success(r) and decision(r)=='done' for r in rows),
          confirmed=sum(success(r) and decision(r)=='done' for r in rows),
          false_rejections=sum(success(r) and decision(r)=='miss' for r in rows),
          caught=sum(not success(r) and decision(r)=='miss' for r in rows),
          review=sum(decision(r)=='review' for r in rows))
    retry=[r for r in rows if r['recheck']]
    loss=[r for r in rows if 'dropped' in r['observation']['attempts']]
    return dict(n=len(rows),ack=summarize(lambda r:'done'),desk=summarize(lambda r:r['observation']['desk_only']),
        paired=summarize(policy),final=summarize(lambda r:r['final'],lambda r:r['after']['success']),
        side_requested=sum(bool(r['observation']['attempts']) for r in rows),
        lost=len(loss),reacquired=sum('captured' in r['observation']['attempts'] for r in loss),
        changed_while_waiting=sum(r['initial']['success']!=good(r) for r in rows),
        retries=len(retry),recovered=sum(not good(r) and r['after']['success'] for r in retry),
        harmed=sum(good(r) and not r['after']['success'] for r in retry))
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--freeze',action='store_true')
    ap.add_argument('--out',type=Path,default=Path('rerun'))
    args=ap.parse_args()
    if args.freeze:
        if (HERE/'frozen.json').exists():raise SystemExit('Protocol already frozen')
        freeze()
        return
    validate()
    m=mj.MjModel.from_xml_path(str(SORT_SCENE))
    cam=Cameras(m)
    args.out.mkdir(exist_ok=False)
    folder=args.out/'rgb'
    folder.mkdir()
    rows=[]
    with (args.out/'trials.jsonl').open('w') as log:
        for row in json.loads((HERE/'design.json').read_text()):
            result=episode(row,m,cam,folder)
            rows.append(result)
            print(json.dumps(result,allow_nan=False),file=log,flush=True)
            if len(rows)%20==0:print(len(rows),flush=True)
    obj=summary(rows)
    dump(args.out/'scores.json',dict(all=obj,conditions={k:summary([r for r in rows if r['kind']==k]) for k in sorted(set(r['kind'] for r in rows))}))
    print(obj)
if __name__=='__main__':main()
