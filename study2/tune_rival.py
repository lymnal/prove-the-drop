"""Pick the partial-retreat rival's settings on the SAME development states the lift test was tuned on (layouts B and C, old block).

Rule, fixed before running: fewest false approvals, then most verified, then most supported, then fastest.
    python tune_rival.py OUT_DIR
"""
import collections, json, sys, time
from pathlib import Path
import bench2, design, run2
GRID = {f'p{mm}_{tag}': dict(mm=mm, seconds=s, settle=w, open_settle=o)
        for mm in (47.5, 52, 60) for tag, s, w, o in (('calm', .8, .4, 0.), ('fast', .65, .25, 0.), ('pause', .8, .4, .25))}
GRID['p52_stay'] = dict(mm=52, lower=False)

if __name__ == '__main__':
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); t = time.time()
    cand = json.loads((bench2.FROZEN/'candidate.json').read_text())
    conf = {'candidate': ['lift', cand], **{k: ['partial', v] for k, v in GRID.items()}}
    cases = design.build('dev', 240)+[dict(c, id=c['id']+1000) for c in design.build('pilot', 240)]
    names = ['blind_retry', *conf]; run2.execute(cases, conf, names, out/'ledger.jsonl')
    rows = [json.loads(l) for l in (out/'ledger.jsonl').read_text().splitlines()]
    print(collections.Counter(r['status'] for r in rows), round(time.time()-t), 's'); [print(r['error'], r['where']) for r in rows if r['status'] == 'error']
    ok = [r for r in rows if r['status'] == 'ok']; res = {}
    for n in names:
        a = [r['arms'][n] for r in ok]
        res[n] = dict(false=sum(x['wrong'] for x in a), verified=sum(x['verified'] for x in a), supported=sum(x['supported'] for x in a), mean_s=round(sum(x['seconds'] for x in a)/len(a), 3),
                      max_s=max(x['seconds'] for x in a), refused=sum(bool(x['refused']) for x in a), reviews=sum(x['verdict'] == 'review' for x in a)); print(f'{n:12s}', res[n])
    best = min(GRID, key=lambda n: (res[n]['false'], -res[n]['verified'], -res[n]['supported'], res[n]['mean_s'])); print('chosen', best, GRID[best])
    (out/'summary.json').write_text(json.dumps(dict(states=len(ok), rule=__doc__, results=res, chosen=best, settings=GRID[best]), indent=1))
