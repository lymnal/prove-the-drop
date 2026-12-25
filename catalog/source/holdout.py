"""Exploratory stress test. See compliance/plan.json. Never changes the main benchmark."""
import lift_bench as lb
from lift_bench import Path,json,mp,F,mj,ex,score,OPEN,sense,classify,np
import hashlib
def design():
    rng=np.random.default_rng(70944909)
    for j in range(256):
        yield dict(id=1+j,kind='parked_low',condition='adhesion' if j<192 else ('jaw' if j<224 else 'park'),persistent=bool(j%2),
            z=float(rng.uniform(25.9,27.2)),gap=float(rng.uniform(1,1.65)),
            target=['red_tray','green_tray'][j//2%2],color=['orange','blue'][j//4%2],
            seed=int(rng.integers(2**31)),offset=rng.uniform([-11,-16,-11],[11,16,11]).round(4).tolist(),
            noisy=bool(j//8%2),tau=[.01,.03,.06,.1,.16,.22][j//32%6],break_mm=[None,6.][j//16%2])
def run(r):
    model,cam=lb.model,lb.camera
    model.eq_solref[0,0]=r['tau']
    model.eq_solimp[0,:2]=[.90,.95]
    env=F.prepare(model,r)
    first=sense(env,cam,r,1)
    initial=score(env)
    out=dict(case=r,first=first,initial=initial,arms={})
    if first['decision']!='done':return out
    for name in ('lift','local','separate'):
        clone,step=F.clone,mj.mj_step
        active=[]
        def bind(src):
            e=clone(src)
            active.append(e)
            return e
        def monitored(m,d):
            nonlocal peak,broken
            step(m,d)
            if d is not active[0].data:return
            g=d.body('gripper')
            b=d.body('block').xpos
            peak=max(peak,1000*np.linalg.norm(b-env.data.body('block').xpos))
            if r['break_mm'] and d.eq_active[0]:
                error=1000*np.linalg.norm(b-g.xpos-g.xmat.reshape(3,3)@m.eq_data[0,3:6])
                if error>r['break_mm']:
                    d.eq_active[0]=0
                    broken=True
        peak,broken=0.,False
        F.clone,mj.mj_step=bind,monitored
        try:
            if name=='lift':
                a=lb.run_arm('lift',env,cam,r,first,initial)
            elif name=='separate':
                from separation import separate
                e=F.clone(env)
                def issue_open():
                    if not r['persistent']:e.data.eq_active[0]=0
                    e._go(e._tool_point(),e.prev[-1] if r['persistent'] else OPEN,.65)
                    e.settle(.25)
                readings=[]
                def observe(seq):
                    readings.append(sense(e,cam,r,seq))
                    return readings[-1]
                verdict=separate(e,issue_open,observe)
                a=dict(decision=verdict,final=score(e),retry='open',seconds=round(e.data.time-first['time'],4))
            else:
                e=F.clone(env)
                p=e._tool_point().copy()
                if not r['persistent']:e.data.eq_active[0]=0
                e._go(p,e.prev[-1] if r['persistent'] else OPEN,.65)
                e.settle(.25)
                low=sense(e,cam,r,2)
                verdict=low['decision']
                if verdict=='done':
                    F.lift(e)
                    verdict=classify(low,sense(e,cam,r,3))
                    if verdict=='retained':verdict='miss'
                a=dict(decision=verdict,final=score(e),retry='open',seconds=round(e.data.time-first['time'],4))
        finally:F.clone,mj.mj_step=clone,step
        ok=a['final']['success']
        out['arms'][name]=dict(decision=a['decision'],seconds=a['seconds'],reopen=bool(a['retry']),placed=ok,
            approved_attached=bool(a['decision']=='done' and active[0].data.eq_active[0]),harmed=initial['success'] and not ok,
            false_done=a['decision']=='done' and not ok,peak_mm=round(float(peak),3),broken=broken)
        if name=='separate':out['arms'][name]['observations']=readings
        assert a['seconds']<=5
    return out
if __name__=='__main__':
    import camera,sys
    p=Path(sys.argv[1]);p.mkdir()
    rows=list(design())
    ex.dump(p/'plan.json',dict(cases=rows,files=lb.hashes(),alternative=hashlib.sha256(Path('separation.py').read_bytes()).hexdigest(),driver=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        plan='Exploratory synthetic compliance sweep on a fresh seed. Same thresholds. Vary weld time constant and optional 6 mm translation error release. Compare lift first, local open first and 30 mm open first with return on uncertainty on every initial approval. Inspect false approvals, active bonds at approval, harm and peak block excursions above 5 mm.'))
    camera.compile_renderer()
    with (p/'ledger.jsonl').open('x') as f,mp.get_context('spawn').Pool(4,initializer=lb.initialize) as pool:
        for rec in pool.imap(run,rows):print(json.dumps(rec),file=f,flush=True)
