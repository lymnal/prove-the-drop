"""Check completeness and recompute the local follow-up tables. Standard library only."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
POLICIES = ['candidate', 'partial', 'guarded']
NAMES = ['Hosted rule (local)', 'One look', 'One look + motion check']


def require(ok, message):
    if not ok:
        raise ValueError(message)


def aggregate(rows, method):
    items = [row['arms'][method] for row in rows]
    counts = Counter(a['verdict'] for a in items)
    verified, wrong, supported = (sum(a[k] for a in items) for k in ('verified', 'wrong', 'supported'))
    require(counts['done'] == verified + wrong, 'Approval totals differ')
    return dict(n=len(rows),verified=verified,wrong=wrong,review=counts['review'],miss=counts['miss'],
                supported=supported,refused=sum(bool(a['refused']) for a in items),
                seconds=round(sum(a['seconds'] for a in items)/len(items),4))


def evaluate(ledger=HERE/'results.jsonl'):
    plan = json.loads((HERE/'plan.json').read_text())
    for f, h in plan['files'].items():
        require(hashlib.sha256((ROOT/f).read_bytes()).hexdigest() == h, 'Changed file '+f)
    rows = [json.loads(line) for line in ledger.read_text().splitlines()]
    cases = plan['cases']
    require([r['id'] for r in rows] == [c['id'] for c in cases] == list(range(1,307)), 'Missing, extra or reordered cases')
    for row in rows:
        require(row['status']=='ok' and sorted(row['arms'])==sorted(POLICIES), 'Incomplete case '+str(row['id']))
        for a in row['arms'].values():
            require(a['verdict'] in ('done','review','miss') and 0 <= a['seconds'] <= 5, 'Unexpected action')
            require(a['wrong']==(a['verdict']=='done' and not a['released']), 'Wrong approval flag')
            require(a['verified']==(a['verdict']=='done' and a['released']), 'Wrong release flag')
    summary = {}
    for group, n in [('primary',20),('stretch',8),('stuck',6)]:
        group_rows = [(c,r) for c,r in zip(cases,rows) if c['set']==group]
        for cell in ['all']+[x+'-'+y for x in 'BCD' for y in ['std','small','tall']]:
            sample = [r for c,r in group_rows if cell=='all' or c['layout']+'-'+c['block']==cell]
            require(len(sample)==n*(9 if cell=='all' else 1), 'Unbalanced cells')
            summary[group+'/'+cell] = {key:aggregate(sample,key) for key in POLICIES}
    p,s=summary['primary/all'],summary['stuck/all']
    g,b=p['guarded'],p['partial']
    checks=dict(fewer_frozen_errors=s['guarded']['wrong'] < s['partial']['wrong'],
                no_primary_errors=g['wrong']==0,
                verified_within_5pp=g['verified']>=b['verified']-.05*g['n'],
                added_time_within_250ms=g['seconds']<=b['seconds']+.25)
    return dict(checks=checks,qualifies=all(checks.values()),results=summary)


if __name__=='__main__':
    data=evaluate()
    for group in ([] if '--quiet' in sys.argv else ['primary','stretch','stuck']):
        print(group,data['results'][group+'/all'])
    print(data['checks'], 'Qualifies:',data['qualifies'])
    path=HERE/'summary.json'
    if '--save' in sys.argv:
        path.write_text(json.dumps(data,indent=2)+'\n')
    else:
        require(data==json.loads(path.read_text()), 'Published summary differs')
        print('All 306 results and all 9 cells in each stratum checked.')
