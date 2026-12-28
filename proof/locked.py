"""Public repeat. No case may run until this method and plan are on the separate public branch."""
import argparse
import json
import multiprocessing as mp
from . import settle as previous
from . import experiment as ex
from .confirm import digest, FILES

SEED=45112607
PLAN=ex.HERE/'public-plan.json'
LEDGER=ex.HERE/'public-results.jsonl'

def protocol():
    rng=ex.np.random.default_rng(SEED)
    rows=[]
    for layout,block in ex.bench2.CELLS:
        for family,n in previous.SCHEDULE:
            for _ in range(n):
                case=ex.design2.case(rng,len(rows)+1,layout,block,family)
                case['sensor']['jaw_sigma']=0.
                rows.append(case)
    files=FILES+['proof/settle.py','proof/locked.py']
    plan=dict(seed=SEED,n=len(rows),counts_per_cell=dict(previous.SCHEDULE),
        ordered_states_sha256=digest(json.dumps(rows,sort_keys=True,allow_nan=False).encode()),
        files={f:digest((ex.ROOT/f).read_bytes()) for f in files},
        scope='New local MuJoCo repeat with a truthful, quantized jaw. No Cyberwave runs or hardware. Randomized simulated attachments, no prevalence estimate. All arms see the same starting states. Read the full specification in proof/PUBLIC.md.',
        prior='Before posting this plan we ran 216 pilot states, a 1098-state follow-up and 1134 states comparing dwell. In the last main set the longer dwell changed false approvals from five to zero and verified releases from 707 to 687. In 36 stretch states errors rose from four to six. This public repeat uses a fresh seed. No change to any method.',
        primary='1008 main cases, 288 park and 720 bond (up to 44 mm nominal stretch). Candidate = 0.45 s dwell with both motion tests. Targets jointly: zero false approvals, verified count at most 1 percentage point below the 0.25 s one-look method over all 1008 cases, and mean elapsed time at most 0.25 s above the 0.25 s motion check.',
        secondary='90 frozen side feeds. Target every case sent to review. Also report 36 longer bonds separately, no target. Report all arms for each set, all misses, counts and time even if a target fails.',
        rules='One seed. No early success stop, exclusions, tuning or replacement states. Failed initializations or changed inputs abort the run. A technical restart uses the same plan and seed. A done verdict counts only if the independent physical scorer passes and the bond is inactive.')
    return rows,plan

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['freeze','run','reproduce'])
    p.add_argument('--workers',type=int,default=3)
    a=p.parse_args()
    rows,plan=protocol()
    if a.action=='freeze':
        with PLAN.open('x') as f:
            print(json.dumps(plan,indent=2,sort_keys=True),file=f)
        print(len(rows),'planned',digest(PLAN.read_bytes()))
        return
    if plan!=json.loads(PLAN.read_text()):
        raise RuntimeError('Changed plan, states or methods')
    dest=LEDGER if a.action=='run' else ex.ROOT/'logs'/'public-repeat.jsonl'
    dest.parent.mkdir(exist_ok=True)
    with dest.open('x' if a.action=='run' else 'w') as f,mp.get_context('spawn').Pool(a.workers) as pool:
        for i,r in enumerate(pool.imap(previous.score,rows,chunksize=3),1):
            print(json.dumps(r,sort_keys=True,allow_nan=False,separators=(',',':')),file=f,flush=True)
            if i%90==0:
                print(i,'checked',flush=True)
    if dest.read_bytes()!=LEDGER.read_bytes():
        raise ValueError('Ledger differs')
    print(len(rows),'cases',digest(dest.read_bytes()))

if __name__=='__main__':
    main()
