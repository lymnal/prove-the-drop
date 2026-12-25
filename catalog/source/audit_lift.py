"""Independent arithmetic from per-case decisions and raw contact summaries. Stdlib only."""
import json,hashlib,statistics
from pathlib import Path
def read(k):return list(map(json.loads,open(k+'/ledger.jsonl')))
def verify(s):
    return s['centered'] and s['min_floor_N']>.001 and s['max_sum_finger_normal_N']<.001 and s['max_m_s']<.01 and s['max_rad_s']<.1
for suite in ['fresh','regression']:
    data=read(suite)
    assert len(data)==(544 if suite=='fresh' else 472)
    if suite=='fresh':
        freeze=json.load(open('fresh/freeze.json'))
        assert [r['case'] for r in data]==freeze['cases']
        for k,v in freeze['files'].items():assert hashlib.sha256(Path(k).read_bytes()).hexdigest()==v
        assert data[:len(read('trial_run'))]==read('trial_run')
    for r in data:
        assert verify(r['initial'])==r['initial']['success']
        for a in r['arms'].values():
            ok=verify(a['final'])
            assert ok==a['final']['success']
            assert (ok and a['decision']=='done')==a['verified']
            assert (not ok and a['decision']=='done')==a['false_done']
    print(suite,len(data))
    for n in data[0]['arms']:
        print(n, sum(verify(r['arms'][n]['final']) for r in data),sum(r['arms'][n]['false_done'] for r in data))
c=read('compliance')
p=json.load(open('compliance/plan.json'))
assert [r['case'] for r in c]==p['cases']
assert hashlib.sha256(Path('compliance.py').read_bytes()).hexdigest()==p['driver']
for tau in [.01,.03,.06,.1,.16,None]:
    q=[r for r in c if (tau is None or tau==r['case']['tau']) and r['arms']]
    print(tau,len(q),'initial successes',sum(r['initial']['success'] for r in q))
    for k in ('lift','local'):
        a=[r['arms'][k] for r in q]
        print(k,{j:sum(s[j] for s in a) for j in ['false_done','approved_attached','harmed','placed','reopen','broken']},'verified',sum(s['decision']=='done' and s['placed'] for s in a),'peak>5',sum(s['peak_mm']>5 for s in a),'mean',round(statistics.mean(s['seconds'] for s in a),3))
