"""Independent fixture transfer on SO-101. Actions and sensing are simulated locally."""
from pathlib import Path
import argparse,hashlib,json,statistics,multiprocessing as mp
import numpy as np
from station import assemble
from fixture import mj,ex,score,clone,prepare,reopen
from lift_bench import sense,OPEN
from separation import verify_separation
from approach import inspect_release
POLICIES=['static','blind','stop_high','return']
def design():
    rng=np.random.default_rng(56123807)
    for i in range(240):
        group=['park','jaw','adhesion','adhesion','adhesion'][i//48]
        yield dict(id=i+1,kind='held_low' if group=='jaw' else 'parked_low',condition=group,
            persistent=bool(group!='park' and i%2),z=float(rng.uniform(25.9,27.2)),gap=float(rng.uniform(1,1.65)),
            target=['red_tray','green_tray'][i//2%2],color=['orange','blue'][i//4%2],
            seed=int(rng.integers(2**31)),offset=rng.uniform([-11,-16,-11],[11,16,11]).round(4).tolist(),
            noisy=bool(i//8%2),tau=[.01,.03,.06,.1,.16,.22][(i%48)//8],break_mm=[None,6.,10.][i//48%3])
def state(m,cam,r):
    m.eq_solref[0,0]=r['tau']
    e=prepare(m,r)
    return e,sense(e,cam,r,1)
def play(e0,cam,r,first,policy,trace=None):
    e=clone(e0)
    if trace is not None:trace.append(e.data.qpos.copy())
    old=mj.mj_step
    def step(m,d):
        old(m,d)
        if d is not e.data:return
        if d.eq_active[0] and r['break_mm']:
            g=d.body('gripper')
            error=1000*np.linalg.norm(d.body('block').xpos-g.xpos-g.xmat.reshape(3,3)@m.eq_data[0,3:6])
            if error>r['break_mm']:d.eq_active[0]=0
        if trace is not None:trace.append(d.qpos.copy())
    def issue():
        if not r['persistent']:e.data.eq_active[0]=0
        e._go(e._tool_point(),e.prev[-1] if r['persistent'] else OPEN,.65)
        e.settle(.25)
    observations=[]
    def observe(seq):
        v=sense(e,cam,r,seq)
        observations.append(v)
        return v
    mj.mj_step=step
    try:
        if policy=='blind':
            reopen(e,r['persistent'])
            verdict=observe(2)['decision']
        elif first['decision']!='done' or policy=='static':verdict=first['decision']
        elif policy=='return':verdict=inspect_release(e,first,r['target'],issue,observe)
        elif policy=='stop_high':
            p=e._tool_point().copy()
            issue()
            low=observe(2)
            verdict='review'
            if low['decision']=='done':
                e._go(p+[0.,0.,.030],e.prev[-1],.65)
                e.settle(.55)
                if verify_separation(low,observe(3)):verdict='done'
        else:raise ValueError(policy)
    finally:mj.mj_step=old
    end=score(e)
    attached=bool(e.data.eq_active[0])
    ok=end['success'] and not attached
    dt=round(e.data.time-first['time'],4)
    assert dt<=5
    return dict(verdict=verdict,observations=observations,seconds=dt,physics=end,bond=attached,
        verified=ok and verdict=='done',wrong=not ok and verdict=='done',supported=end['min_floor_N']>.001)
def trial(r):
    e,first=state(model,cam,r)
    initial=score(e)
    out={p:play(e,cam,r,first,p) for p in POLICIES}
    assert initial==score(e)
    return dict(case=r,first=first,initial=initial,arms=out)
def init():
    global model,cam
    import lift_bench as lb
    lb.initialize()
    model=assemble()
    cam=ex.Cameras(model)
def summary(rows):
    result={}
    for p in POLICIES:
        a=[r['arms'][p] for r in rows]
        result[p]=dict(n=len(a),approved=sum(x['verdict']=='done' for x in a),
            verified=sum(x['verified'] for x in a),wrong=sum(x['wrong'] for x in a),
            reviews=sum(x['verdict']=='review' for x in a),bonded=sum(x['bond'] for x in a),
            supported=sum(x['supported'] for x in a),physics_pass=sum(x['physics']['success'] for x in a),
            mean_s=round(statistics.mean(x['seconds'] for x in a),4))
    return result
def write(folder,rows):
    report={k:summary([r for r in rows if k=='all' or r['case']['condition']==k]) for k in ['all','park','jaw','adhesion'] if k=='all' or any(r['case']['condition']==k for r in rows)}
    ex.dump(folder/'summary.json',report)
    print(report['all'])
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    p.add_argument('--workers',type=int,default=4)
    a=p.parse_args()
    ex.validate()
    rows=list(design())
    a.out.mkdir()
    files={f:hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in ['station.py','transfer.py','approach.py','separation.py','fixture.py','lift_bench.py','score_release.py','frozen.json']}
    ex.dump(a.out/'plan.json',dict(files=files,cases=rows,seed=56123807,
      rule='Every row counts. An approval requires the 100 ms test and no active bond. Compare return vs identical probe ending high on support after withholding. Blind always reopens and retreats. Static means first verdict. No parameter selection from test rows.'))
    import camera
    camera.compile_renderer()
    with (a.out/'ledger.jsonl').open('x') as f,mp.get_context('spawn').Pool(a.workers,initializer=init) as pool:
        for rec in pool.imap(trial,rows):print(json.dumps(rec),file=f,flush=True)
    write(a.out,list(map(json.loads,open(a.out/'ledger.jsonl'))))
