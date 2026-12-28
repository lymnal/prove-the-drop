"""Generate and reproduce a separate local experiment using the existing paired physics bench."""
import sys, hashlib, json, argparse, multiprocessing as mp
from pathlib import Path
import numpy as np
from .adapters import P, ROOT, extract, thumb
from .gate import verify_release
from dataclasses import asdict
sys.path.insert(0,str(ROOT/'study2'))
import bench2, design2, protocol2, rivals
from evidence import is_open

HERE=Path(__file__).resolve().parent
SEED=8510273
SCHEDULE=[('park',6),('adhesion',10),('stretch',4),('stuck',4)]
def plan():
    rng=np.random.default_rng(SEED)
    rows=[]
    for layout,block in bench2.CELLS:
        for family,n in SCHEDULE:
            for _ in range(n):
                c=design2.case(rng,len(rows)+1,layout,block,family)
                c['sensor']['jaw_sigma']=0.
                rows.append(c)
    inputs=protocol2.FILES+['proof/'+f+'.py' for f in ('gate','adapters','experiment')]
    return dict(seed=SEED,cases=rows,files={f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in inputs},
        question='With truthful jaw readings, can a lift prevent false completion compared with jaw and static vision? Are 80 mm worth the extra motion?',
        criteria='Report main, stretch and frozen separately, including all errors and refusals. Main target: fewer false approvals than both passive rules, retain at least 90% of the one-look verified count. Report benefit and loss. Never pool as hosted. 80 mm is exploratory.',
        scope='Local MuJoCo only. No jaw fault and zero jaw noise. Same fault generator as the previous study, new states. Simulated bonds, not material measurements.')

class SensorTrial(bench2.Trial):
    def packet(self, env, history, seq, frozen):
        p=super().packet(env,history,seq,frozen)
        self.desks.append(thumb(p.desk.image) if p.desk is not None else None)
        return p

def one_look(first,cal,center):
    cfg=rivals.Partial(**json.loads((ROOT/'study2/rival.json').read_text()))
    return (yield from rivals.partial(first,cal,center,cfg))

def measured(a,cal,center):
    return 'done' if is_open(a.jaw) else 'review'
    yield

def probe(desks, features, distance):
    def apply(first,cal,center):
        if first.alive is None or not P.over_tray(first,center):
            yield P.Wait(.10)
            first=yield P.Observe()
        if first.alive is None or not P.over_tray(first,center):
            return 'review'
        before=desks[-1]
        yield P.Open(settle=0.)
        yield P.Lift(distance,.65 if distance==52 else 1.,.25)
        last=yield P.Observe()
        if not last.valid:
            yield P.Wait(.10)
            last=yield P.Observe()
        data=extract(first,last,center,(before,desks[-1]))
        features.update(asdict(data))
        decision=verify_release(data,window_s=1.8 if distance==52 else 2.15,target_mm=distance)
        if decision.verdict!='done':
            yield P.Lower()
        return decision.verdict
    return apply

_cache={}
def score(c):
    key=c['layout'],c['block']
    if key not in _cache:
        _cache.clear()
        _cache[key]=bench2.Station(*key)
    tr=SensorTrial(_cache[key],c)
    if tr.excluded:
        raise RuntimeError('Could not set up case '+str(c['id']))
    out={'id':c['id'],'arms':{}}
    for name in ('jaw','photo','one','probe52','probe80'):
        tr.desks=[]
        e={}
        policy={'jaw':measured,'photo':P.static,'one':one_look}.get(name)
        if policy is None:
            policy=probe(tr.desks,e,int(name[-2:]))
        stats,reads=tr.run(name,policy,cache=False)
        row={k:stats[k] for k in ('verdict','wrong','verified','released','bond','seconds','refused','supported')}
        if name=='jaw':
            out['jaw_rad']=reads[0].jaw
        if e:
            row['evidence']=e
        out['arms'][name]=row
    if bench2.B.score(tr.env)!=tr.initial:
        raise ValueError('Initial state changed')
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['freeze','run','reproduce'])
    p.add_argument('--workers',type=int,default=3)
    args=p.parse_args()
    f=HERE/'plan.json'
    cfg=plan()
    if args.action=='freeze':
        with f.open('x') as out:
            print(json.dumps(cfg,allow_nan=False,sort_keys=True),file=out)
        print(len(cfg['cases']),'cases. Local plan SHA256',hashlib.sha256(f.read_bytes()).hexdigest())
        return
    if cfg!=json.loads(f.read_text()):
        raise ValueError('Plan or inputs changed')
    official=HERE/'cases.jsonl'
    dest=official if args.action=='run' else ROOT/'logs'/'honest-rerun.jsonl'
    dest.parent.mkdir(exist_ok=True)
    with dest.open('x' if args.action=='run' else 'w') as out,mp.get_context('spawn').Pool(args.workers) as pool:
        for i,r in enumerate(pool.imap(score,cfg['cases'],chunksize=3),1):
            print(json.dumps(r,sort_keys=True,allow_nan=False),file=out,flush=True)
            if i%24==0:
                print(i,'checked',flush=True)
    if dest.read_bytes()!=official.read_bytes():
        raise ValueError('Ledger differs')
    print('All 216 rows complete',hashlib.sha256(dest.read_bytes()).hexdigest())

if __name__=='__main__':
    main()
