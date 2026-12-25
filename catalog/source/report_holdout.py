import json,hashlib,statistics
from pathlib import Path
for suite in ('compliance','holdout'):
    c=list(map(json.loads,open(suite+'/ledger.jsonl')))
    p=json.load(open(suite+'/plan.json'))
    assert [r['case'] for r in c]==p['cases']
    assert hashlib.sha256(Path(suite+'.py').read_bytes()).hexdigest()==p['driver']
    if suite=='holdout':assert hashlib.sha256(Path('separation.py').read_bytes()).hexdigest()==p['alternative']
    out={}
    for condition in ['all','adhesion','jaw','park',.01,.03,.06,.10,.16,.22]:
        q=[r for r in c if (condition=='all' or condition==r['case']['condition'] or (r['case']['condition']=='adhesion' and condition==r['case']['tau'])) and r['arms']]
        if not q:continue
        z=out[str(condition)]=dict(n=len(q),initial_pass=sum(r['initial']['success'] for r in q))
        for k in q[0]['arms']:
            a=[r['arms'][k] for r in q]
            z[k]={j:sum(s[j] for s in a) for j in ['false_done','approved_attached','harmed','placed','reopen','broken']}
            z[k].update(verified=sum(s['decision']=='done' and s['placed'] for s in a),reviews=sum(s['decision']=='review' for s in a),over5mm=sum(s['peak_mm']>5 for s in a),mean=round(statistics.mean(s['seconds'] for s in a),4))
    print(suite,out['all'])
    Path(suite+'/summary.json').write_text(json.dumps(out,indent=2))
