"""Replay any timed-out actions to the exact 5 s cutoff. No success credit without a verdict."""
import lift_bench as lb
from lift_bench import Path,json,F,mj,score,mp,ex
class Cutoff(Exception):pass
def run(row):
    r=row['case']
    env=F.prepare(lb.model,r)
    first=lb.sense(env,lb.camera,r,1)
    assert first==row['first'] and score(env)==row['initial']
    out={}
    for name,a in row['arms'].items():
        if a['seconds']<=5:continue
        clone,step=F.clone,mj.mj_step
        active=[]
        def bind(src):
            e=clone(src)
            active.append(e)
            return e
        def monitor(m,d):
            step(m,d)
            if d is active[0].data and d.time>=first['time']+5-1e-6:raise Cutoff
        F.clone,mj.mj_step=bind,monitor
        try:lb.run_arm(name,env,lb.camera,r,first,row['initial'])
        except Cutoff:pass
        finally:F.clone,mj.mj_step=clone,step
        assert abs(active[0].data.time-first['time']-5)<1e-6
        out[name]=score(active[0])
    return r['id'],out
if __name__=='__main__':
    import camera
    rows=list(map(json.loads,open('fresh/ledger.jsonl')))[400:]
    camera.compile_renderer()
    with mp.get_context('spawn').Pool(3,initializer=lb.initialize) as pool:
        data=dict(pool.map(run,[r for r in rows if any(a['seconds']>5 for a in r['arms'].values())]))
    out={}
    for n in lb.ARMS:
        done=[r['arms'][n] for r in rows if r['arms'][n]['seconds']<=5]
        cut=[q[n] for q in data.values() if n in q]
        out[n]=dict(n=len(rows),timeouts=len(cut),verified=sum(a['verified'] for a in done),false_done=sum(a['false_done'] for a in done),placed=sum(a['final']['success'] for a in done)+sum(a['success'] for a in cut))
    print(out)
    ex.dump(Path('deadline.json'),dict(ordinary=out,at_cutoff=data))
