"""Separate, seeded follow-up. This script never modifies the two historical studies."""
import argparse
import hashlib
import json
import multiprocessing
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT/'study2'))
import bench2
import design2
import protocol2
import run2
from guard import guarded

_cache = {}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def plan():
    seed = 28122026
    design2.SEEDS['followup'] = seed
    cases = design2.build('followup', 20, 8, 6)
    files = protocol2.FILES + ['challenge/compare.py', 'challenge/guard.py', 'study2/protocol2.py']
    return dict(seed=seed, scope='Paired local simulation only. Same generator as Study 2. New seed, same known failure families.',
                decision='Compare against both earlier methods. Report all strata separately, including all refusals, errors and exclusions. '
                'Prefer guarded over one-look only if it reduces frozen-feed false approvals, keeps primary false approvals at zero, '
                'loses at most 5 percentage points of primary verified releases and adds no more than 0.25 s on average in primary. '
                'Do not change the hosted method or claim superiority on soft bonds.',
                cases=cases, files={f:sha(ROOT/f) for f in files},
                configs=dict(candidate=['lift', json.loads((ROOT/'study/candidate.json').read_text())],
                             partial=['partial', json.loads((ROOT/'study2/rival.json').read_text())]))


def single(job):
    case, configs = job
    try:
        key = case['layout'], case['block']
        if key not in _cache:
            _cache.clear()
            _cache[key] = bench2.Station(*key)
        tr = bench2.Trial(_cache[key], case)
        policies = run2.table(configs)
        policies['guarded'] = guarded
        result = dict(id=case['id'], status='excluded' if tr.excluded else 'ok', arms={})
        for name in ['candidate', 'partial', 'guarded']:
            arm, _ = tr.run(name, policies[name])
            result['arms'][name] = {k:arm[k] for k in
                  ('verdict','verified','wrong','supported','seconds','refused','actions','released','bond')}
        if bench2.B.score(tr.env) != tr.initial:
            raise RuntimeError('Shared state changed')
        return result
    except Exception as exc:
        return dict(id=case['id'], status='error', error=type(exc).__name__+': '+str(exc))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['freeze','run','rerun'])
    p.add_argument('--workers', type=int, default=4)
    a = p.parse_args()
    path = HERE/'plan.json'
    settings = plan()
    if a.action == 'freeze':
        with path.open('x') as f:
            json.dump(settings,f,indent=1)
            f.write('\n')
        print(len(settings['cases']), 'states frozen', sha(path))
        return
    if json.loads(path.read_text()) != settings:
        raise ValueError('Plan, generator or file hashes changed')
    ledger = HERE/'results.jsonl' if a.action=='run' else ROOT/'logs'/'followup.jsonl'
    ledger.parent.mkdir(exist_ok=True)
    with ledger.open('x') as out, multiprocessing.get_context('spawn').Pool(a.workers) as pool:
        jobs = [(case, settings['configs']) for case in settings['cases']]
        for i,row in enumerate(pool.imap(single, jobs, chunksize=3),1):
            print(json.dumps(row,allow_nan=False),file=out,flush=True)
            if i % 30 == 0 or row['status'] != 'ok':
                print(i,row['status'],row.get('error',''),flush=True)
    if a.action == 'rerun' and ledger.read_bytes() != (HERE/'results.jsonl').read_bytes():
        raise SystemExit('Rerun differs. Inspect logs/followup.jsonl')
    print('Completed',len(jobs),'cases')


if __name__ == '__main__':
    main()
