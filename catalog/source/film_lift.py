"""Re-render the recorded policy from simulation states at 40 samples per simulated second."""
import lift_bench as lb
from lift_bench import F,ex,mj,Path,json
from PIL import Image
rows=list(map(json.loads,open('fresh/ledger.jsonl')))
m=F.model_for_trials()
cam=ex.Cameras(m)
out=Path('../liftShots')
out.mkdir(exist_ok=True)
for case in (201,101,102,1):
    row=rows[case-1]
    r=row['case']
    assert not r['noisy']
    e=F.prepare(m,r)
    first=lb.sense(e,cam,r,1)
    states=[e.data.qpos.copy()]
    active=[]
    old,orig=mj.mj_step,F.clone
    def bind(src):
        f=orig(src)
        active.append(f.data)
        return f
    def record(model,d,*args,**kwargs):
        res=old(model,d,*args,**kwargs)
        if d is active[0]:states.append(d.qpos.copy())
        return res
    F.clone,mj.mj_step=bind,record
    try:result=lb.run_arm('lift',e,cam,r,first,row['initial'])
    finally:F.clone,mj.mj_step=orig,old
    assert first==row['first'] and result==row['arms']['lift']
    print(case,len(states),[x['top'] for x in [first]+result['observations']],flush=True)
    d=mj.MjData(m)
    assert abs((len(states)-1)*m.opt.timestep-result['seconds'])<1e-5
    for i in range(round(40*result['seconds'])+1):
        d.qpos[:]=states[round(i/40/m.opt.timestep)]
        mj.mj_forward(m,d)
        frame=cam.render(d,'side',scale=4)
        if i==0:Image.fromarray(frame[::4,::4]).save(out/f'full{case}.png')
        Image.fromarray(frame[4*160:4*259,4*142:4*308]).save(out/f'{case}_{i}.png',compress_level=1)
