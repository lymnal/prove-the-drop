"""Paired analysis of a ledger, following protocol.json. Standard library + numpy.

    python analyze.py RUN_DIR
"""
import collections
import json
import math
import sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
PRIMARY = ('park', 'jaw', 'adhesion')
CAND, BASE, BLIND, RIVAL = 'candidate', 'lift_return', 'blind', 'blind_retry'
B, SEED = 10000, 5512


def binom_cdf(k, n, p):
    return sum(math.comb(n, i)*p**i*(1-p)**(n-i) for i in range(k+1))


def clopper(k, n, a=.05):
    """Exact two-sided interval for a proportion."""
    if n == 0:
        return [0., 1.]
    def solve(f):
        lo, hi = 0., 1.
        for _ in range(60):
            mid = (lo+hi)/2
            lo, hi = (mid, hi) if f(mid) else (lo, mid)
        return round((lo+hi)/2, 5)
    low = 0. if k == 0 else solve(lambda p: 1-binom_cdf(k-1, n, p) < a/2)
    high = 1. if k == n else solve(lambda p: binom_cdf(k, n, p) > a/2)
    return [low, high]


def mcnemar(b, c):
    n = b+c
    return 1. if n == 0 else min(1., 2*sum(math.comb(n, i) for i in range(min(b, c)+1))/2**n)


def bootstrap(rows, f):
    """95% interval for the mean paired difference; states resampled within layout x family."""
    rng = np.random.default_rng(SEED)
    strata = collections.defaultdict(list)
    for r in rows:
        strata[r['case']['layout'], r['case']['family']].append(float(f(r)))
    total = np.zeros(B)
    for v in strata.values():
        v = np.array(v)
        total += v[rng.integers(0, len(v), (B, len(v)))].sum(1)
    d = total/len(rows)
    return dict(mean=round(float(np.mean([f(r) for r in rows])), 5), ci95=[round(float(x), 5) for x in np.percentile(d, [2.5, 97.5])])


def policy_table(rows, names):
    out = {}
    for n in names:
        a = [r['arms'][n] for r in rows]
        k = len(a); done = sum(x['verdict'] == 'done' for x in a); wrong = sum(x['wrong'] for x in a)
        s = [x['seconds'] for x in a]
        out[n] = dict(n=k, verified=sum(x['verified'] for x in a), approved=done, false_approvals=wrong,
                      false_per_trial_ci95=clopper(wrong, k), false_per_approval_ci95=clopper(wrong, done),
                      supported=sum(x['supported'] for x in a), review=sum(x['verdict'] == 'review' for x in a),
                      miss=sum(x['verdict'] == 'miss' for x in a), released_not_approved=sum(x['released'] and x['verdict'] != 'done' for x in a),
                      mean_s=round(float(np.mean(s)), 4), median_s=round(float(np.median(s)), 3), p95_s=round(float(np.percentile(s, 95)), 3),
                      max_s=max(s))
    return out


def paired(rows, a, b):
    out = {}
    for k in ('verified', 'supported', 'wrong'):
        x = [r['case']['id'] for r in rows if r['arms'][a][k] and not r['arms'][b][k]]
        y = [r['case']['id'] for r in rows if r['arms'][b][k] and not r['arms'][a][k]]
        out[k] = dict(only_first=len(x), only_second=len(y), mcnemar_p=mcnemar(len(x), len(y)), ids_first=x[:12], ids_second=y[:12],
                      diff=bootstrap(rows, lambda r: r['arms'][a][k]-r['arms'][b][k]))
    out['seconds'] = bootstrap(rows, lambda r: r['arms'][a]['seconds']-r['arms'][b]['seconds'])
    return out


def evidence_ablation(rows, scales):
    """Same observation stream (forced 30 mm probe), different subsets of evidence."""
    is_open = lambda j: j is not None and abs(j-.55) <= .05
    def rules(r):
        s = scales[r['case']['layout']]; o = r['arms']['forced_probe']['readings']; a, lo, hi = o
        rise = None if None in (lo['top'], hi['top']) else abs(lo['top']-hi['top'])
        still = rise is not None and rise <= 4*s
        travel = None not in (lo['z'], hi['z']) and 25 <= 1000*(hi['z']-lo['z']) <= 35
        jaw = all(is_open(x['jaw']) for x in o)
        return {'camera, before lift': a['camera'] == 'done', 'encoder, before lift': is_open(a['jaw']), 'combined, before lift': a['decision'] == 'done',
                'camera, across lift': lo['camera'] == hi['camera'] == 'done' and still, 'encoder, across lift': jaw and travel,
                'combined, across lift': lo['decision'] == hi['decision'] == 'done' and still and travel}
    out = {}
    for r in rows:
        before, after = r['initial']['success'] and not r['injected'], r['arms']['forced_probe']['released']
        for k, yes in rules(r).items():
            truth = before if 'before' in k else after
            c = out.setdefault(k, dict(n=0, released=0, approved=0, correct=0, false=0))
            c['n'] += 1; c['released'] += truth; c['approved'] += yes; c['correct'] += yes and truth; c['false'] += yes and not truth
    for c in out.values():
        c['false_per_approval_ci95'] = clopper(c['false'], c['approved']) if c['approved'] < 1000 else None
    return out


def gates(rows, errors, total):
    t = policy_table(rows, (CAND, BASE, BLIND)); v = paired(rows, CAND, BASE); w = paired(rows, CAND, BLIND); x = paired(rows, CAND, RIVAL)
    layouts = {L: sum(r['arms'][CAND]['verified']-r['arms'][BASE]['verified'] for r in rows if r['case']['layout'] == L) for L in 'BC'}
    g = {
        'G1 no candidate false approval': t[CAND]['false_approvals'] == 0,
        'G2 more verified than lift_return (CI > 0)': v['verified']['diff']['ci95'][0] > 0,
        'G3a more supported than blind (CI > 0)': w['supported']['diff']['ci95'][0] > 0,
        'G3b faster than blind (CI < 0)': w['seconds']['ci95'][1] < 0,
        'G4 verified not worse than blind (CI > -2 pp)': w['verified']['diff']['ci95'][0] > -.02,
        'G4b verified not worse than blind_retry (CI > -2 pp)': x['verified']['diff']['ci95'][0] > -.02,
        'G5 support not worse than lift_return (CI > -1 pp)': v['supported']['diff']['ci95'][0] > -.01,
        'G6 within 5 s, errors <= 1%': t[CAND]['max_s'] <= 5.0001 and errors <= .01*total,
        'G7 same direction in both layouts': all(d > 0 for d in layouts.values()),
    }
    return dict(gates=g, promote=all(g.values()), layout_gain=layouts)


def main(folder):
    rows = [json.loads(l) for l in (folder/'ledger.jsonl').read_text().splitlines()]
    rows.sort(key=lambda r: r['case']['id'])
    plan = json.loads((folder/'plan.json').read_text())
    assert [r['case'] for r in rows] == plan['cases'], 'ledger incomplete or altered'
    names = plan['policies']
    ok = [r for r in rows if r['status'] == 'ok']
    main_rows = [r for r in ok if r['case']['family'] in PRIMARY]
    scales = {L: json.loads((HERE/f'calibration_{L}.json').read_text())['scale'] for L in 'BC'}
    fam = lambda f: [r for r in ok if r['case']['family'] == f]
    control = fam('control')+fam('park')
    refused = [(r['case']['id'], n) for r in ok for n in names if r['arms'][n]['refused']]
    out = dict(
        attempted=len(rows), status=dict(collections.Counter(r['status'] for r in rows)),
        excluded_ids=[r['case']['id'] for r in rows if r['status'] == 'excluded'],
        errors=[(r['case']['id'], r['error']) for r in rows if r['status'] == 'error'], refused_moves=refused,
        primary=policy_table(main_rows, names),
        by_family={f: policy_table(fam(f), names) for f in dict.fromkeys(r['case']['family'] for r in rows)},
        by_layout={L: policy_table([r for r in main_rows if r['case']['layout'] == L], names) for L in 'BC'},
        paired_vs_lift_return=paired(main_rows, CAND, BASE), paired_vs_blind=paired(main_rows, CAND, BLIND),
        paired_vs_blind_retry=paired(main_rows, CAND, RIVAL),
        paired_by_family={f: {o: {k: {m: v[m] for m in ('only_first', 'only_second', 'mcnemar_p')} for k, v in paired(fam(f), CAND, o).items() if k != 'seconds'}
                              for o in (BASE, BLIND, RIVAL)} for f in PRIMARY},
        evidence=dict(primary=evidence_ablation(main_rows, scales), **{f: evidence_ablation(fam(f), scales) for f in ('jaw_true', 'frozen')}),
        natural_failures=dict(uninjected_states=len(control), placement_failed=[r['case']['id'] for r in control if not r['before']['success']],
                              ci95=clopper(sum(not r['before']['success'] for r in control), len(control))),
        false_approval_examples={n: [dict(id=r['case']['id'], family=r['case']['family'], layout=r['case']['layout'], tau=round(r['case']['tau'], 4), break_mm=r['case']['break_mm'])
                                     for r in ok if r['arms'][n]['wrong']][:25] for n in names if n not in ('static', 'wait')},
        decision=gates(main_rows, sum(r['status'] == 'error' for r in rows), len(rows)))
    (folder/'analysis.json').write_text(json.dumps(out, indent=1))
    return out


if __name__ == '__main__':
    o = main(Path(sys.argv[1]))
    print(json.dumps(dict(status=o['status'], primary=o['primary'], decision=o['decision'], vs_return=o['paired_vs_lift_return'], vs_blind=o['paired_vs_blind'], vs_blind_retry=o['paired_vs_blind_retry']), indent=1))
