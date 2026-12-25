"""Descriptive stress set, run AFTER the holdout. Same generator, but every bond is softer than anything the holdout contained.
It cannot promote or tune anything. It measures how the frozen candidate fails outside its range.

    python stress.py OUT_DIR
"""
import json, sys
from pathlib import Path
import numpy as np
import analyze, design, run
from analyze_logspace import binom_cdf
SEED = 60606; BANDS = [(.30, .32), (.32, .34), (.34, .45)]

if __name__ == '__main__':
    analyze.binom_cdf = binom_cdf
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); rng = np.random.default_rng(SEED); cases = []
    for i in range(300):
        c = design.case(rng, i+1, 'BC'[i % 2], 'adhesion'); c['tau'] = float(rng.uniform(*BANDS[i//2 % 3])); cases.append(c)
    cfg = dict(candidate=json.loads((run.HERE/'candidate.json').read_text()))
    names = ['blind', 'blind_retry', 'lift_return', 'candidate']
    run.execute(cases, cfg, names, out/'ledger.jsonl')
    rows = [json.loads(l) for l in (out/'ledger.jsonl').read_text().splitlines()]; assert all(r['status'] == 'ok' for r in rows)
    res = {}
    for lo, hi in [*BANDS, (.30, .45)]:
        r = [x for x in rows if lo <= x['case']['tau'] < hi]
        res[f'{lo:.2f}-{hi:.2f}'] = {n: dict(n=len(r), verified=sum(x['arms'][n]['verified'] for x in r), false=sum(x['arms'][n]['wrong'] for x in r),
                                            supported=sum(x['arms'][n]['supported'] for x in r), review=sum(x['arms'][n]['verdict'] == 'review' for x in r), false_ci95=analyze.clopper(sum(x['arms'][n]['wrong'] for x in r), len(r))) for n in names}
        for n in names: print(f'{lo:.2f}-{hi:.2f}', n, res[f'{lo:.2f}-{hi:.2f}'][n])
    (out/'summary.json').write_text(json.dumps(dict(seed=SEED, status='descriptive, after holdout', stretch_mm='488*tau^2', bands=res), indent=1))
