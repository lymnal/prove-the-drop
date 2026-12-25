"""Paired interventions on the eight frozen cases that blind retreat won. Each change is one factor at a time.

    python losses.py OUT.json
"""
import json, multiprocessing as mp, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
JAW, BOND = (53, 79, 81, 91), (218, 220, 222, 224)
CAND = dict(probe_mm=52, probe_s=.8, probe_settle=.4, alive_check=True)


def variants(c):
    yield 'as recorded', {}
    if c['id'] in JAW:
        yield 'noise off', dict(noisy=False)
        yield 'noise on', dict(noisy=True)
        for z in (26.0, 26.4, 26.8, 27.2): yield f'release height {z} mm', dict(z=z)
    else:
        yield 'noise off', dict(noisy=False)
        for t in (.06, .08, .12, .14): yield f'tau {t}', dict(tau=t)
        for b in (4., 5., 7., 8.): yield f'break at {b} mm', dict(break_mm=b)
        yield 'never breaks', dict(break_mm=None)


def job(c):
    import bench as B, policies as P
    s = B.Station('B'); out = []
    for label, change in variants(c):
        case = dict(c, layout='B', family=c['condition'], sensor='legacy', **{}); case.update(change)
        t = B.Trial(s, case); rec = dict(id=c['id'], change=label, first=None, arms={})
        for n, f in (('blind', P.blind), ('lift_return', P.lift_return), ('candidate', lambda a, b, d: P.adaptive(a, b, d, P.Config(**CAND)))):
            a, _ = t.run(n, f)
            rec['first'] = [a['readings'][0]['top'], a['readings'][0]['reason']]
            rec['arms'][n] = dict(verified=a['verified'], wrong=a['wrong'], supported=a['supported'], bond=a['bond'], stretch=a['peak_stretch_mm'], seconds=a['seconds'], verdict=a['verdict'])
        out.append(rec)
    return out


if __name__ == '__main__':
    rows = [json.loads(l) for l in (HERE.parents[0]/'catalog/source/catalog_run/ledger.jsonl').read_text().splitlines()]
    with mp.get_context('spawn').Pool(4) as p: out = sum(p.map(job, [rows[i-1]['case'] for i in JAW+BOND], chunksize=1), [])
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1))
    for r in out:
        print(r['id'], f"{r['change']:24s} top {r['first'][0]} {r['first'][1][:18]:18s}", ' | '.join(f"{k}: {'VER' if a['verified'] else 'FALSE' if a['wrong'] else a['verdict']+('/sup' if a['supported'] else '')} s={a['stretch']}" for k, a in r['arms'].items()))
