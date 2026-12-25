"""Paired exploratory baselines on holdout, revised policy on previous challenge."""
from lift_bench import *
import lift_bench as lb
from approach import inspect_release
def run(task):
    suite,row=task
    r=row['case']
    m,cam=lb.model,lb.camera
    m.eq_solref[0,0]=r.get('tau',.01)
    m.eq_solimp[0,:2]=[.90,.95] if suite=='holdout' else [.99,.999]
    env=F.prepare(m,r)
    first=sense(env,cam,r,1)
    initial=score(env)
    assert first==row['first'] and initial==row['initial']
    results={}
    for name in (['existing','wait','blind'] if suite=='holdout' else ['separate']):
        clone,step=F.clone,mj.mj_step
        active=[]
        def bind(src):
            e=clone(src)
            active.append(e)
            return e
        def monitor(m,d):
            step(m,d)
            if d is active[0].data and r.get('break_mm') and d.eq_active[0]:
                g=d.body('gripper')
                error=1000*np.linalg.norm(d.body('block').xpos-g.xpos-g.xmat.reshape(3,3)@m.eq_data[0,3:6])
                if error>r['break_mm']:d.eq_active[0]=0
        F.clone,mj.mj_step=bind,monitor
        try:
            if name=='separate' and first['decision']=='done':
                e=F.clone(env)
                def issue_open():
                    if not r['persistent']:e.data.eq_active[0]=0
                    e._go(e._tool_point(),e.prev[-1] if r['persistent'] else OPEN,.65)
                    e.settle(.25)
                verdict=inspect_release(e,first,r['target'],issue_open,lambda seq:sense(e,cam,r,seq))
                final=score(e)
                dt=e.data.time-first['time']
            else:
                a=lb.run_arm(name,env,cam,r,first,initial)
                verdict,final,dt=a['decision'],a['final'],a['seconds']
        finally:F.clone,mj.mj_step=clone,step
        assert dt<=5
        ok=final['success']
        results[name]=dict(decision=verdict,placed=ok,verified=ok and verdict=='done',false_done=not ok and verdict=='done',
            approved_attached=bool(verdict=='done' and active[0].data.eq_active[0]),harmed=initial['success'] and not ok,seconds=round(dt,4))
    return dict(suite=suite,id=r['id'],arms=results)
if __name__=='__main__':
    import camera
    camera.compile_renderer()
    tasks=[(s,r) for s in ['holdout','fresh'] for r in list(map(json.loads,open(s+'/ledger.jsonl')))[:400]]
    with open('additional.jsonl','x') as f,mp.get_context('spawn').Pool(4,initializer=initialize) as pool:
        for rec in pool.imap(run,tasks):print(json.dumps(rec),file=f,flush=True)
