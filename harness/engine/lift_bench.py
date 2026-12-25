"""Local simulation only. Run from this folder. Each process owns its MuJoCo models."""
import os, json, hashlib, argparse, multiprocessing as mp
from pathlib import Path
import numpy as np
import fixture as F
from fixture import ex,mj,score
from release_check import Evidence,Encoder
from lift_policy import classify
from recovery import plan,execute
from pick_place import OPEN

ARMS=('existing','wait','blind','lift')
FILES=['lift_policy.py','fixture.py','lift_bench.py','release_check.py','recovery.py','score_release.py','frozen.json','PROTOCOL.md']
def hashes():
    return {p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in FILES}
def design():
    rng=np.random.default_rng(85632019)
    rows=[]
    for group,kind,n in [('jaw','held_low',100),('adhesion','parked_low',100),('park','parked_low',100),('clear','none',100),
                         ('ordinary','held_low',24),('ordinary','wrong_tray',24),('ordinary','weak_grip',24),
                         ('ordinary','offcentre',24),('ordinary','early_drop',24),('ordinary','short',24)]:
        for i in range(n):
            ident=len(rows)+1
            rows.append(dict(id=ident,kind=kind,condition=group,persistent=bool(group in ('adhesion','jaw') and i%2),
                z=float(rng.uniform(25.9,27.2)) if group!='ordinary' else 34.,gap=float(rng.uniform(1,1.65)),
                target=['red_tray','green_tray'][i//2%2],color=['orange','blue'][i//4%2],
                seed=int(rng.integers(2**31)),offset=rng.uniform([-11,-16,-11],[11,16,11]).round(4).tolist(),
                noisy=bool(i//8%2)))
    return rows

def sense(e,cam,r,seq):
    mj.mj_forward(e.model,e.data)
    t=float(e.data.time)
    ev=Evidence(calibrated=True)
    req=ev.request(r['target'],t*1000-1)
    rng=np.random.default_rng([r['seed'],seq])
    def capture(view):
        img=cam.render(e.data,view)
        if r['noisy']:
            dx,dy=rng.integers(-8,9,2)
            a=np.pad(img,((8,8),(8,8),(0,0)),mode='edge')[8+dy:488+dy,8+dx:728+dx]
            img=np.clip(a*rng.uniform(.86,1.07)+rng.normal(0,1.5,a.shape),0,255).astype('uint8')
        return ev.ingest(view,ex.CapturedVideoFrame(img,1800000000+t,t,seq))
    desk=capture('desk')
    side=capture('side')
    # The simulator injects an encoder fault here, outside the decision functions.
    jaw=OPEN if r['condition']=='jaw' else float(e.data.joint('gripper').qpos[0])
    if r['noisy']:jaw+=float(rng.normal(0,.009))
    res=ev.decide(req,desk,[side],Encoder(req.nonce,seq,t*1000,jaw),t*1000)
    rgb=res['rgb']
    return dict(time=t,z=F.observed_z(e),top=(rgb.get('side') or {}).get('top'),angle=jaw,
                camera=rgb['decision'],decision=res['decision'],reason=res['reason'],
                action=plan(res,jaw,r['target']))

def run_arm(arm,env,cam,r,first,initial):
    e=F.clone(env)
    observations=[first]
    start=first['time']
    def see():
        x=sense(e,cam,r,len(observations)+1)
        observations.append(x)
        return x
    def finish(decision):
        end=score(e)
        dt=float(e.data.time)-start
        assert dt <= (10.001 if r['condition']=='ordinary' else 5.001)
        return dict(decision=decision,probe=probe,retry=retry,seconds=round(dt,4),
            observations=observations[1:],final=end,false_done=decision=='done' and not end['success'],
            harmed=initial['success'] and not end['success'],verified=end['success'] and decision=='done')
    retry=None
    probe=None
    if arm=='blind':
        retry='blind'
        F.reopen(e,r['persistent'])
        return finish(see()['decision'])
    if first['decision']!='done':
        action=first['action']
        if action:
            retry=action['action']
            if retry=='open':F.reopen(e,r['persistent'])
            else:execute(e,action,r['target'])
            return finish(see()['decision'])
        return finish(first['decision'])
    if arm=='existing':return finish('done')
    if arm=='wait':
        e.settle(.75)
        return finish(see()['decision'])
    # Preserve the prior drive setting. Never infer jaw angle from that setting.
    origin=e._tool_point().copy()
    F.lift(e)
    probe=classify(first,see())
    if probe!='retained':return finish(probe)
    # One release retry over the same tray. Re-probe without sweeping across the desk.
    retry='local_release'
    e._go(origin,e.prev[-1],.50)
    if not r['persistent']:e.data.eq_active[0]=0
    e._go(origin,e.prev[-1] if r['persistent'] else OPEN,.65)
    e.settle(.25)
    low=see()
    if low['decision']!='done':return finish(low['decision'])
    F.lift(e)
    again=classify(low,see())
    return finish('miss' if again=='retained' else again)

def initialize():
    global model,camera
    model=F.model_for_trials()
    # Parent builds renderer once. Each spawned process loads its own copy.
    import camera as cpu,ctypes as ct
    def load():
        lib=ct.CDLL(str(Path('raster.so').resolve()))
        p,i=ct.c_void_p,ct.c_int
        lib.draw.argtypes=[p,p,i,i,ct.c_float,p,p,p,i,p,i,p]
        lib.draw.restype=None
        return lib
    cpu.compile_renderer=load
    camera=ex.Cameras(model)
def trial(r):
    e=F.prepare(model,r)
    first=sense(e,camera,r,1)
    initial=score(e)
    arms={k:run_arm(k,e,camera,r,first,initial) for k in ARMS}
    assert initial==score(e)
    return dict(case=r,first=first,initial=initial,arms=arms)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--workers',type=int,default=4)
    args=p.parse_args()
    ex.validate()
    args.folder.mkdir()
    rows=design()
    ex.dump(args.folder/'freeze.json',dict(files=hashes(),cases=rows,mujoco=mj.__version__))
    import camera as cpu
    cpu.compile_renderer()
    with (args.folder/'ledger.jsonl').open('x') as log,mp.get_context('spawn').Pool(args.workers,initializer=initialize) as pool:
        for result in pool.imap(trial,rows):
            print(json.dumps(result,allow_nan=False),file=log,flush=True)
    assert hashes()==json.loads((args.folder/'freeze.json').read_text())['files']
if __name__=='__main__':main()
