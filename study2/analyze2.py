"""Analysis for the second study, frozen with the plan. Statistics come from the frozen ../study files.

    python analyze2.py RUN_DIR
"""
import collections, json, sys
from pathlib import Path
import bench2                                          # noqa: F401  (import path)
import analyze as A
from analyze_logspace import binom_cdf
A.binom_cdf = binom_cdf
CAND, BASE, RIVAL, PARTIAL = 'candidate', 'lift_return', 'blind_retry', 'partial'


def verdict(d):
    """Frozen wording for one pairing (d = lift test minus rival). Margins as in the first study."""
    ci = lambda k: d[k]['diff']['ci95']
    better = [k for k in ('verified', 'supported') if ci(k)[0] > 0]+(['fewer false'] if ci('wrong')[1] < 0 else [])+(['faster'] if d['seconds']['ci95'][1] < 0 else [])
    worse = [k for k in ('verified', 'supported') if ci(k)[1] < 0]+(['more false'] if ci('wrong')[0] > 0 else [])+(['slower'] if d['seconds']['ci95'][0] > 0 else [])
    return dict(lift_test_better_on=better, lift_test_worse_on=worse,
                rival_not_worse=bool(ci('verified')[1] < .02 and ci('supported')[1] < .01 and ci('wrong')[0] >= 0),
                overall='lift test wins' if better and not worse else 'rival wins' if worse and not better else 'trade-off' if better else 'tie')


def main(folder):
    plan = json.loads((folder/'plan.json').read_text())
    rows = sorted((json.loads(l) for l in (folder/'ledger.jsonl').read_text().splitlines()), key=lambda r: r['case']['id'])
    assert [r['case'] for r in rows] == plan['cases'], 'ledger incomplete or altered'
    names, ok = plan['policies'], [r for r in rows if r['status'] == 'ok']
    main_rows, soft, stuck = ([r for r in ok if r['case']['set'] == k] for k in ('primary', 'stretch', 'stuck'))
    # Bootstrap strata are layout x family in the frozen code. Put the block in the layout key so cells stay fixed.
    keyed = lambda rs: [dict(r, case=dict(r['case'], layout=r['case']['layout']+r['case']['block'])) for r in rs]
    pick = lambda k, v: [r for r in main_rows if r['case'][k] == v]
    def gain(rs, other):
        p = A.paired(keyed(rs), CAND, other); v = p['verified']
        return dict(n=len(rs), gained=v['only_first'], lost=v['only_second'], diff=v['diff'], supported=p['supported']['diff'], seconds=p['seconds']['mean'])
    out = dict(attempted=len(rows), status=dict(collections.Counter(r['status'] for r in rows)),
               excluded_ids=[r['case']['id'] for r in rows if r['status'] == 'excluded'], errors=[(r['case']['id'], r['error']) for r in rows if r['status'] == 'error'],
               refused_moves=[(r['case']['id'], n) for r in ok for n in names if r['arms'][n]['refused']],
               primary=A.policy_table(main_rows, names), stretch=A.policy_table(soft, names), stuck=A.policy_table(stuck, names),
               by_family={f: A.policy_table(pick('family', f), names) for f in A.PRIMARY},
               by_layout={L: A.policy_table(pick('layout', L), names) for L in 'BCD'},
               by_block={b: A.policy_table(pick('block', b), names) for b in bench2.BLOCKS},
               paired={o: A.paired(keyed(main_rows), CAND, o) for o in names if o != CAND},
               paired_stretch={o: A.paired(keyed(soft), CAND, o) for o in (BASE, RIVAL, PARTIAL)},
               gain_vs_original={**{L: gain(pick('layout', L), BASE) for L in 'BCD'}, **{b: gain(pick('block', b), BASE) for b in bench2.BLOCKS}},
               gain_by_cell={f'{L}/{b}': gain([r for r in pick('layout', L) if r['case']['block'] == b], BASE) for L, b in bench2.CELLS},
               false_examples={n: [dict(id=r['case']['id'], layout=r['case']['layout'], block=r['case']['block'], tau=round(r['case']['tau'], 4), stretch_mm=r['arms'][n]['peak_stretch_mm'], set=r['case']['set'])
                                   for r in ok if r['arms'][n]['wrong']] for n in names if n != 'static'})
    out['answers'] = dict(
        Q1_partial_retreat=verdict(out['paired'][PARTIAL]), Q1b_blind_retry=verdict(out['paired'][RIVAL]),
        Q2_gain_holds={k: v['diff']['ci95'][0] > 0 for k, v in out['gain_vs_original'].items()},
        Q3_lift_test_false_approvals=out['primary'][CAND]['false_approvals'])
    (folder/'analysis.json').write_text(json.dumps(out, indent=1)); return out


if __name__ == '__main__':
    o = main(Path(sys.argv[1])); keys = ('n', 'verified', 'false_approvals', 'supported', 'review', 'miss', 'mean_s', 'p95_s', 'max_s')
    print(o['status'], 'excluded', len(o['excluded_ids']), 'errors', o['errors'], 'refused', len(o['refused_moves']))
    for k in ('primary', 'stretch', 'stuck'):
        print('==', k)
        for n, x in o[k].items(): print(f'{n:13s}', *(f'{q}={x[q]}' for q in keys), x['false_per_trial_ci95'])
    for k in ('by_layout', 'by_block', 'by_family'):
        for f, d in o[k].items(): print('==', f, *(f"{n}:{d[n]['verified']}/{d[n]['false_approvals']}/{d[n]['supported']}/{d[n]['mean_s']}" for n in d))
    for n, p in o['paired'].items(): print('lift test vs', n, {m: (v['only_first'], v['only_second'], round(v['mcnemar_p'], 4), v['diff']['ci95']) for m, v in p.items() if m != 'seconds'}, p['seconds'])
    print(json.dumps(o['gain_vs_original'])); print(json.dumps(o['answers'], indent=1))
