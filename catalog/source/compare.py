"""Same first observation for all three policies. Only combined controls recovery."""
import argparse, json
from pathlib import Path
import numpy as np
import experiment as ex
import hard_failures as hf
from release_check import Evidence, Encoder, is_open
from score_release import score
from recovery import plan, execute
from twin_input import load_scene,digest

def protocol():
    base=[dict(r,suite='original') for r in ex.protocol()]
    close=[dict(r,suite='height') for r in json.loads(Path('stress/pairs.json').read_text())]
    random=np.random.default_rng(483131)
    unseen=[]
    for kind in ('none','held_low','parked_low','wrong_tray','weak_grip','offcentre','early_drop','short'):
        for target in ('red_tray','green_tray'):
            for j in range(12):
                unseen.append(dict(id=len(unseen)+1,suite='shift',kind=kind,target=target,
                    color=['blue','orange'][j%2],seed=int(random.integers(10**8)),
                    offset=random.uniform([-12,-17,-14],[12,17,14]).round(4).tolist(),
                    height_mm=int(random.integers(27,37)),interrupt=j%3==0,
                    shape=['narrow','wide'][j//6],noise_seed=int(random.integers(10**8))))
    return base+close+unseen

def sense(env,cam,row,seq,release,folder):
    # New request for each cycle. Only the outer controller grants a second motion.
    stream=Evidence(calibrated=True)
    req=stream.request(row['target'],release*1000)
    rng=np.random.default_rng(row.get('noise_seed',0)+seq)
    noisy=row['suite']=='shift'
    def capture(view):
        ex.mj.mj_forward(env.model,env.data)
        t=float(env.data.time)
        image=cam.render(env.data,view)
        if noisy:
            # Integer boresight shift with edge padding, exposure and read noise.
            dx,dy=rng.integers(-10,11,2)
            crop=np.pad(image,((10,10),(10,10),(0,0)),mode='edge')[10+dy:490+dy,10+dx:730+dx]
            image=np.clip(crop*rng.uniform(.82,1.09)+rng.normal(0,2,crop.shape),0,255).astype('uint8')
        packet=stream.ingest(view,ex.CapturedVideoFrame(image,1800000000+t,t,seq))
        if folder:
            packet[0].image.save(folder/f"{row['suite']}_{row['id']}_{seq}_{view}.png")
        return packet
    desk=capture('desk')
    sides=[]
    if row['interrupt']:
        sides.append(None)
        env.settle(.03)
    sides.append(capture('side'))
    now=float(env.data.time)*1000
    angle=float(env.data.joint('gripper').qpos[0])+(float(rng.normal(0,.015)) if noisy else 0.)
    jaw=Encoder(req.nonce,seq,now,angle)
    result=stream.decide(req,desk,sides,jaw,now)
    decisions=dict(camera=result['rgb']['decision'],encoder='done' if is_open(angle) else 'miss',
                   combined=result['decision'])
    action=plan(result,angle,row['target']) if seq==1 else None
    result['retry']=bool(action)
    return dict(time_ms=now,angle_rad=angle,decisions=decisions,result=result,
                action=action,truth=score(env))

def episode(row,model,cam,folder=None):
    hf.LOW_Z=row.get('height_mm',34)/1000
    env=ex.setup(model,row)
    steps=[]
    try:
        clock=ex.perform(env)
        for seq in (1,2):
            step=sense(env,cam,row,seq,clock,folder)
            steps.append(step)
            if not step['action']:
                break
            clock=execute(env,step['action'],row['target'])
    except RuntimeError as err:
        if 'Cannot reach pose' not in str(err):
            raise
        return dict(scenario=row,steps=steps,abort=str(err))
    return dict(scenario=row,steps=steps)

def run(out,archive=None,twin=None,controls_only=False):
    out.mkdir()
    model,cam=load_scene(out,archive,twin)
    if controls_only:
        return
    rows=protocol()
    ex.dump(out/'design.json',rows)
    files=['compare.py','metrics.py','recovery.py','twin_input.py','release_lab.py','run_twin.py',
           'release_check.py','score_release.py','playground.py','stress/pairs.json','frozen.json']
    ex.dump(out/'manifest.json',dict(inputs={p:digest(Path(p)) for p in files},
                                     design_sha256=digest(out/'design.json')))
    scene=out/'extracted'/'proof_scene.xml' if archive else Path(ex.SORT_SCENE)
    # Geometry dimensions change in x/y only. Keep the desk, cube height and arm fixed.
    models={'standard':(model,cam)}
    for label,half,mass in [('narrow',.013,.018),('wide',.017,.029)]:
        spec=ex.mj.MjSpec.from_file(str(scene))
        block=spec.geom('block_geom')
        block.size[:]=[half,.03-half,.015]
        block.mass=mass
        obj=spec.compile()
        models[label]=obj,ex.Cameras(obj)
    examples={'original':{next(r['id'] for r in rows if r['kind']==k) for k in ('wrong_tray','weak_grip','none','offcentre')},'height':{1,2},'shift':{1,25}}
    with (out/'trials.jsonl').open('x') as f:
        for row in rows:
            save=out if row['id'] in examples[row['suite']] else None
            record=episode(row,*models[row.get('shape','standard')],folder=save)
            print(json.dumps(record,allow_nan=False),file=f,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('--zip',type=Path)
    p.add_argument('--twin')
    p.add_argument('--controls-only',action='store_true')
    args=p.parse_args()
    run(args.out,args.zip,args.twin,args.controls_only)
