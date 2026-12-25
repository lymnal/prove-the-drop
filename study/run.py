"""Run a list of cases through a set of policies. Resumable: finished ids are skipped.

    python run.py OUT_DIR [--workers 7]        (OUT_DIR/plan.json must exist, see protocol.py)
"""
import argparse
import hashlib
import json
import multiprocessing as mp
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
_S = {}


def policies(configs):
    import policies as P
    out = dict(P.BASELINES, forced_probe=P.forced_probe)
    for name, kw in configs.items():
        cfg = P.Config(**kw)
        out[name] = lambda first, cal, center, cfg=cfg: P.adaptive(first, cal, center, cfg)
    return out


def one(job):
    case, configs, names = job
    t = time.time()
    try:
        import bench as B
        s = _S.get(case['layout'])
        if s is None:
            _S.clear(); s = _S[case['layout']] = B.Station(case['layout'])
        trial = B.Trial(s, case)
        table = policies(configs)
        row = dict(case=case, status='excluded' if trial.excluded else 'ok', before=trial.before,
                   initial=trial.initial, injected=trial.injected, arms={})
        for n in names:
            row['arms'][n], _ = trial.run(n, table[n])
        assert B.score(trial.env) == trial.initial, 'a policy changed the shared starting state'
    except Exception as exc:                                     # logged, never dropped
        row = dict(case=case, status='error', error=f'{type(exc).__name__}: {exc}',
                   where=traceback.format_exc().strip().splitlines()[-3:])
    row['wall_s'] = round(time.time()-t, 3)
    return row


def compile_renderer():
    import sys
    sys.path.insert(0, str(HERE.parent/'catalog'/'source'))
    import camera
    camera.compile_renderer()


def execute(cases, configs, names, ledger, workers=7):
    done = set()
    if ledger.exists():
        good = [l for l in ledger.read_text().splitlines(keepends=True) if l.endswith('\n')]
        ledger.write_text(''.join(good))
        done = {json.loads(l)['case']['id'] for l in good}
    # Layout order keeps each worker from rebuilding stations back and forth.
    todo = sorted((c for c in cases if c['id'] not in done), key=lambda c: (c['layout'], c['id']))
    with ledger.open('a') as log, mp.get_context('spawn').Pool(workers) as pool:
        for k, row in enumerate(pool.imap_unordered(one, [(c, configs, names) for c in todo], chunksize=4), 1):
            print(json.dumps(row, allow_nan=False), file=log, flush=True)
            if k % 200 == 0:
                print(k, 'of', len(todo), flush=True)
    return len(done), len(todo)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out', type=Path); p.add_argument('--workers', type=int, default=7)
    a = p.parse_args()
    plan = json.loads((a.out/'plan.json').read_text())
    for f, h in plan['files'].items():
        if hashlib.sha256((HERE/f).read_bytes()).hexdigest() != h:
            raise SystemExit(f'{f} changed after the plan was frozen')
    t = time.time()
    skipped, ran = execute(plan['cases'], plan['configs'], plan['policies'], a.out/'ledger.jsonl', a.workers)
    print(f'{ran} states run, {skipped} already present, {time.time()-t:.0f} s')


if __name__ == '__main__':
    main()
