"""Replay revised controller on held-out cases and check against frozen motion records."""
import lift_bench as lb
from lift_bench import F,ex,Path,json,mp,OPEN,score,sense,mj,np
from approach import inspect_release
import argparse
def replay(row):
    m,cam=lb.model,lb.camera
    r=row['case']
    m.eq_solref[0,0]=r['tau']
    m.eq_solimp[0,:2]=[.90,.95]
    env=F.prepare(m,r)
    initial=score(env)
    first=sense(env,cam,r,1)
    assert first==row['first'] and initial==row['initial']
    e=F.clone(env)
    old=mj.mj_step
    def monitor(m,d):
        old(m,d)
        if d is e.data and r['break_mm'] and d.eq_active[0]:
            g=d.body('gripper')
            error=1000*np.linalg.norm(d.body('block').xpos-g.xpos-g.xmat.reshape(3,3)@m.eq_data[0,3:6])
            if error>r['break_mm']:d.eq_active[0]=0
    def issue_open():
        if not r['persistent']:e.data.eq_active[0]=0
        e._go(e._tool_point(),e.prev[-1] if r['persistent'] else OPEN,.65)
        e.settle(.25)
    obs=[]
    def observe(seq):
        obs.append(sense(e,cam,r,seq))
        return obs[-1]
    mj.mj_step=monitor
    try:decision=inspect_release(e,first,r['target'],issue_open,observe)
    finally:mj.mj_step=old
    a=row['arms']['separate']
    assert obs==a['observations'] and decision==a['decision']
    assert abs(e.data.time-first['time']-a['seconds'])<1e-5
    final=score(e)
    assert final['success']==a['placed']
    return dict(id=r['id'],first=first['decision'],edge_pixels=[x['top'] for x in obs],decision=decision,
        seconds=a['seconds'],physics=final['success'],attached=bool(e.data.eq_active[0]),
        min_floor_N=final['min_floor_N'],max_speed_m_s=final['max_m_s'])
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--case',type=int,default=130,choices=range(1,257),metavar='1..256')
    parser.add_argument('--all',action='store_true')
    args=parser.parse_args()
    import camera
    ex.validate()
    rows=list(map(json.loads,open('holdout/ledger.jsonl')))
    camera.compile_renderer()
    if args.all:
        with mp.get_context('spawn').Pool(4,initializer=lb.initialize) as pool:
            out=pool.map(replay,rows)
        print('Verified',len(out),'replays')
        for d in ('done','review'):
            v=[r for r in out if r['decision']==d]
            print(d,len(v),'attached',sum(r['attached'] for r in v),'pass physics',sum(r['physics'] for r in v))
        ex.dump(Path('replay_results.json'),out)
    else:
        lb.initialize()
        print(json.dumps(replay(rows[args.case-1]),indent=2))
