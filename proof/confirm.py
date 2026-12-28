"""Locked local follow-up. Regenerate the case list from the seed before running any policy."""
from . import experiment as ex
import argparse
import hashlib
import json
import multiprocessing as mp

SEED = 28123911
SCHEDULE = [('park', 32), ('adhesion', 80), ('stuck', 10)]
FILES = ex.protocol2.FILES + ['proof/'+f+'.py' for f in ('__init__','gate','adapters','experiment','confirm')]
PLAN = ex.HERE/'protocol.json'
LEDGER = ex.HERE/'results.jsonl'

def digest(data):
    return hashlib.sha256(data).hexdigest()

def design():
    rng = ex.np.random.default_rng(SEED)
    rows = []
    for layout, block in ex.bench2.CELLS:
        for family, count in SCHEDULE:
            for _ in range(count):
                case = ex.design2.case(rng, len(rows)+1, layout, block, family)
                case['sensor']['jaw_sigma'] = 0.
                rows.append(case)
    return rows

def protocol(rows):
    return dict(
        question='Can a 52 mm lift reject false completions with an honest jaw? How much does comparing frames add beyond the same lift with a final look?',
        population='Local MuJoCo only. 3 layouts x 3 blocks. True jaw with encoder quantization. No spoof, no extra jaw noise. Scripted bonds with nominal stretch up to 44 mm. Artificial fault prevalence.',
        seed=SEED, counts_per_cell=dict(SCHEDULE), n=len(rows),
        ordered_states_sha256=digest(json.dumps(rows, sort_keys=True, allow_nan=False).encode()),
        files={f:digest((ex.ROOT/f).read_bytes()) for f in FILES},
        endpoints=[
            'Primary: 1008 park or adhesion cases. Target zero false approvals and fewer than jaw alone and static vision. Count verified successes over ALL cases, target no more than one percentage point below a final look after the same lift.',
            'Descriptive: 90 bond cases with a side image frozen from the first frame. Target review on every case. Count lost approvals and false approvals separately.',
            'Report all results even when targets fail. Compare approvals, physical releases, refusals and simulated time. Do not pool groups or claim field rates. The probe can itself break a bond.',
        ],
        prior='The 216-case pilot saw 0/144 false approvals on the main mix, 2/36 on longer bonds and 0/36 on stuck video using the 52 mm probe. The 80 mm lift was refused. No tuning on these new states.',
        comparison='Each policy starts from its own clone. Reuse exact packets only for identical action histories within the same case. No exclusions. Abort on failed initialization or changed inputs.')

def score(case):
    key = case['layout'],case['block']
    if key not in ex._cache:
        ex._cache.clear()
        ex._cache[key] = ex.bench2.Station(*key)
    trial = ex.SensorTrial(ex._cache[key],case)
    if trial.excluded:
        raise RuntimeError('Initialization failed at '+str(case['id']))
    trial.desks = []
    features, arms = {}, {}
    policies = dict(probe52=ex.probe(trial.desks,features,52),one=ex.one_look,
                    photo=ex.P.static,jaw=ex.measured)
    for name, policy in policies.items():
        stats,reads = trial.run(name,policy,cache=name!='probe52')
        arms[name] = {k:stats[k] for k in ('verdict','wrong','verified','released','bond','seconds','refused','supported')}
        if name=='probe52' and features:
            arms[name]['evidence']=features
    if ex.bench2.B.score(trial.env)!=trial.initial:
        raise RuntimeError('Initial state changed')
    return dict(id=case['id'],layout=case['layout'],block=case['block'],family=case['family'],
                jaw_rad=reads[0].jaw,arms=arms)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['freeze','run','reproduce'])
    p.add_argument('--workers',type=int,default=3)
    args=p.parse_args()
    rows=design()
    plan=protocol(rows)
    if args.action=='freeze':
        with PLAN.open('x') as f:
            print(json.dumps(plan,sort_keys=True,indent=2),file=f)
        print(len(rows),'states. Protocol SHA256',digest(PLAN.read_bytes()))
        return
    if json.loads(PLAN.read_text())!=plan:
        raise RuntimeError('Protocol, code or cases changed')
    dest=LEDGER if args.action=='run' else ex.ROOT/'logs'/'confirmation.jsonl'
    dest.parent.mkdir(exist_ok=True)
    with dest.open('x' if args.action=='run' else 'w') as f, mp.get_context('spawn').Pool(args.workers) as pool:
        for i,r in enumerate(pool.imap(score,rows,chunksize=4),1):
            print(json.dumps(r,allow_nan=False,sort_keys=True,separators=(',',':')),file=f,flush=True)
            if i%90==0:
                print(i,'checked',flush=True)
    if LEDGER.read_bytes()!=dest.read_bytes():
        raise RuntimeError('Ledger differs')
    print(len(rows),'cases. Ledger SHA256',digest(dest.read_bytes()))

if __name__=='__main__':
    main()
