from pathlib import Path
import json,csv,sys
from collections import Counter

def stats(rows,arm):
    a=[r['arms'][arm] for r in rows]
    return dict(n=len(a),initial_ok=sum(r['initial']['success'] for r in rows),
        false_approvals=sum(s['false_done'] for s in a),
        valid_approvals=sum(r['initial']['success'] and s['verified'] for r,s in zip(rows,a)),
        reviews=sum(s['decision']=='review' for s in a),
        harmed=sum(s['harmed'] for s in a),
        final_placed=sum(s['final']['success'] for s in a),
        verified=sum(s['verified'] for s in a),
        corrected=sum(not r['initial']['success'] and s['verified'] for r,s in zip(rows,a)),
        retries=sum(bool(s['retry']) for s in a),
        probes=sum(bool(s['probe']) for s in a),
        mean_s=round(sum(s['seconds'] for s in a)/len(a),4) if a else None)
def report(p):
    rows=list(map(json.loads,(p/'ledger.jsonl').read_text().splitlines()))
    assert [r['case'] for r in rows]==json.loads((p/'freeze.json').read_text())['cases']
    groups={'all':rows,'challenge':rows[:400],'initially_approved':[r for r in rows[:400] if r['first']['decision']=='done']}
    for k in ['jaw','adhesion','park','clear','ordinary']:
        groups[k]=[r for r in rows if r['case']['condition']==k]
    groups['persistent']=[r for r in rows if r['case']['persistent']]
    groups['transient']=[r for r in rows if r['case']['condition'] in ['jaw','adhesion'] and not r['case']['persistent']]
    groups['noisy']=[r for r in rows if r['case']['noisy']]
    out={k:{arm:stats(g,arm) for arm in ['existing','wait','blind','lift']} for k,g in groups.items()}
    (p/'summary.json').write_text(json.dumps(out,indent=2))
    with (p/'results.csv').open('w') as f:
        w=csv.writer(f)
        w.writerow('id condition kind persistent noisy target init_success init_decision arm probe retry seconds decision final_success false_done harmed verified'.split())
        for r in rows:
            for name,s in r['arms'].items():
                w.writerow([r['case'][k] for k in 'id condition kind persistent noisy target'.split()]+[r['initial']['success'],r['first']['decision'],name]+[s[k] for k in ['probe','retry','seconds','decision']]+[s['final']['success'],s['false_done'],s['harmed'],s['verified']])
    for k in ['all','challenge','initially_approved','ordinary','persistent']:
        print(k)
        for a,d in out[k].items():print(a,*d.values())
if __name__=='__main__':report(Path(sys.argv[1]))
