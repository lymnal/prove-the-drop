"""Exploratory, after main results. Unconditional in-place open then lift on every initial approval."""
from lift_bench import *
from summarize_lift import stats
def run(record):
    r=record['case']
    m,cam=lb.model,lb.camera
    e=F.prepare(m,r)
    a=sense(e,cam,r,1)
    assert a==record['first'] and score(e)==record['initial'] and a['decision']=='done'
    p=e._tool_point().copy()
    if not r['persistent']:e.data.eq_active[0]=0
    e._go(p,e.prev[-1] if r['persistent'] else OPEN,.65)
    e.settle(.25)
    low=sense(e,cam,r,2)
    if low['decision']=='done':
        F.lift(e)
        verdict=classify(low,sense(e,cam,r,3))
        if verdict=='retained':verdict='miss'
    else:verdict=low['decision']
    end=score(e)
    return dict(case=r,initial=record['initial'],arms=dict(local=dict(decision=verdict,final=end,retry='open',probe='check',
        verified=verdict=='done' and end['success'],seconds=round(e.data.time-a['time'],4),
        false_done=verdict=='done' and not end['success'],harmed=record['initial']['success'] and not end['success'])))
import lift_bench as lb
if __name__=='__main__':
    import camera
    camera.compile_renderer()
    a=list(map(json.loads,Path('fresh/ledger.jsonl').read_text().splitlines()))[:400]
    with mp.get_context('spawn').Pool(3,initializer=initialize) as pool:
        out=pool.map(run,[r for r in a if r['first']['decision']=='done'])
    ex.dump(Path('local_control.json'),out)
    print(stats(out,'local'))
