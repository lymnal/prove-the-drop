"""Deviation from the frozen plan, numerical only.

analyze.py (frozen) overflows a float in the exact binomial interval when n is about 1,200. This wrapper computes
the same binomial sum in log space and changes nothing else. Metrics, gates and seeds come from the frozen file.

    python analyze_logspace.py RUN_DIR
"""
import json
import math
import sys
from pathlib import Path
import analyze


def binom_cdf(k, n, p):
    if k < 0: return 0.
    if k >= n: return 1.
    if p <= 0: return 1.
    if p >= 1: return 0.
    c, a, b = math.lgamma(n+1), math.log(p), math.log1p(-p)
    return min(1., math.fsum(math.exp(c-math.lgamma(i+1)-math.lgamma(n-i+1)+i*a+(n-i)*b) for i in range(k+1)))


if __name__ == '__main__':
    old = analyze.binom_cdf
    worst = max(abs(old(k, n, p)-binom_cdf(k, n, p)) for n in (7, 60, 240) for k in range(0, n, 3) for p in (.01, .2, .5, .93))
    assert worst < 1e-10, worst
    analyze.binom_cdf = binom_cdf
    o = analyze.main(Path(sys.argv[1]))
    def t(d):
        for n, x in d.items():
            print(f'{n:13s}', *(f'{k}={x[k]}' for k in ('n', 'verified', 'false_approvals', 'supported', 'review', 'miss', 'released_not_approved', 'mean_s', 'median_s', 'p95_s', 'max_s')), x['false_per_trial_ci95'], x['false_per_approval_ci95'])
    print(o['status'], 'excluded', o['excluded_ids'], 'errors', o['errors'], 'refused', o['refused_moves']); t(o['primary']); print(json.dumps(o['decision'], indent=1))
    for k in ('paired_vs_lift_return', 'paired_vs_blind', 'paired_vs_blind_retry'): print(k, json.dumps(o[k]))
    for k in ('by_family', 'by_layout'):
        for f, d in o[k].items(): print('==', f); t({n: d[n] for n in ('static', 'blind', 'blind_retry', 'lift_return', 'reacq30', 'tall_only', 'candidate')})
    print(json.dumps(o['evidence'])); print(o['natural_failures']); print({k: v[:14] for k, v in o['false_approval_examples'].items()})
