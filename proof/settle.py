"""One engineering revision after case 787. Change only the post-lift dwell and test fresh states."""
import json, argparse, multiprocessing as mp
from dataclasses import replace
from . import confirm as base
from . import experiment as ex

SEED=9281655
SCHEDULE=[('park',32),('adhesion',80),('stuck',10),('stretch',4)]
FILE=ex.HERE/'settle-plan.json'
LEDGER=ex.HERE/'settle.jsonl'

def with_dwell(policy):
    """Wrap a sensor-only coroutine. All requests except the dwell are unchanged."""
    def run(first,cal,center):
        machine=policy(first,cal,center)
        reply=None
        while True:
            try:
                action=machine.send(reply)
            except StopIteration as stop:
                return stop.value
            if isinstance(action,ex.P.Lift):
                action=replace(action,settle=.45)
            reply=yield action
    return run

def design():
    rng=ex.np.random.default_rng(SEED)
    rows=[]
    for layout,block in ex.bench2.CELLS:
        for family,n in SCHEDULE:
            for _ in range(n):
                c=ex.design2.case(rng,len(rows)+1,layout,block,family)
                c['sensor']['jaw_sigma']=0.
                rows.append(c)
    cfg=dict(seed=SEED,counts_per_cell=dict(SCHEDULE),n=len(rows),
        files={f:base.digest((ex.ROOT/f).read_bytes()) for f in base.FILES+['proof/settle.py']},
        ordered_states_sha256=base.digest(json.dumps(rows,sort_keys=True,allow_nan=False).encode()),
        rationale='Exploratory revision following a visible miss in confirmation 787. After the bond broke the part was supported but still moving. Give it two additional 100 ms scoring windows to settle, staying below the 1.8 s observation window on the regular path. Retrying can exceed that limit and trigger review.',
        change='The single change on the new arm is a dwell of 0.45 instead of 0.25 s. Same pose, timing gate, thresholds and speed. Unchanged one-look and 0.25 s probe are controls.',
        evaluation='Local MuJoCo, 9 equal cells. Main 1008, frozen 90, longer bonds 36. Same artificial distribution and unaltered jaw encoder as the previous trial. No exclusions. Fresh seed. No further tuning. Show all three groups separately.',
        targets='Primary: zero false approvals, verified count no more than one percentage point below the fast probe, average time increase at most 0.25 s. Frozen: every case referred. Stretch descriptive only. Report paired misses and gains regardless of direction. Never infer a universal rate or a hosted result.')
    return rows,cfg

def score(c):
    key=c['layout'],c['block']
    if key not in ex._cache:
        ex._cache.clear()
        ex._cache[key]=ex.bench2.Station(*key)
    trial=ex.SensorTrial(ex._cache[key],c)
    if trial.excluded:
        raise RuntimeError('Initialization failed at '+str(c['id']))
    arms={}
    for name in ('probe52','one','settled'):
        trial.desks=[]
        features={}
        policy=ex.probe(trial.desks,features,52)
        if name=='one':
            policy=ex.one_look
        if name=='settled':
            policy=with_dwell(policy)
        stats,_=trial.run(name,policy,cache=name=='one')
        row={k:stats[k] for k in ('verdict','wrong','verified','released','bond','seconds','refused','supported')}
        if features:
            row['evidence']=features
        arms[name]=row
    if ex.bench2.B.score(trial.env)!=trial.initial:
        raise RuntimeError('Initial state changed')
    return dict(id=c['id'],layout=c['layout'],block=c['block'],group=c['set'],family=c['family'],arms=arms)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['freeze','run','reproduce'])
    p.add_argument('--workers',type=int,default=3)
    args=p.parse_args()
    rows,plan=design()
    if args.action=='freeze':
        with FILE.open('x') as f:
            print(json.dumps(plan,sort_keys=True,indent=2),file=f)
        print(len(rows),'states',base.digest(FILE.read_bytes()))
        return
    if plan!=json.loads(FILE.read_text()):
        raise ValueError('Protocol or inputs changed')
    dest=LEDGER if args.action=='run' else ex.ROOT/'logs'/'dwell.jsonl'
    dest.parent.mkdir(exist_ok=True)
    with dest.open('x' if args.action=='run' else 'w') as out,mp.get_context('spawn').Pool(args.workers) as pool:
        for i,r in enumerate(pool.imap(score,rows,chunksize=3),1):
            print(json.dumps(r,separators=(',',':'),allow_nan=False,sort_keys=True),file=out,flush=True)
            if i%90==0:
                print(i,'checked',flush=True)
    if dest.read_bytes()!=LEDGER.read_bytes():
        raise RuntimeError('Ledger differs')
    print(len(rows),'cases',base.digest(dest.read_bytes()))

if __name__=='__main__':
    main()
