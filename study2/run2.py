"""Run cases through policies for the second study. Resumable, one Station per (layout, block) per worker.

    python run2.py OUT_DIR [--workers 7]        (OUT_DIR/plan.json must exist, see protocol2.py)
"""
import argparse, hashlib, json, multiprocessing as mp, time, traceback
from pathlib import Path
HERE = Path(__file__).resolve().parent
_S = {}


def table(configs):
    """`configs`: name -> [kind, settings], kind 'lift' for the frozen lift test and 'partial' for the new rival."""
    import bench2                                      # noqa: F401  (sets the import path)
    import policies as P, rivals as R
    out = dict(P.BASELINES)
    for name, (kind, kw) in configs.items():
        f, cfg = (P.adaptive, P.Config(**kw)) if kind == 'lift' else (R.partial, R.Partial(**kw))
        out[name] = lambda a, b, c, f=f, cfg=cfg: f(a, b, c, cfg)
    return out


def one(job):
    case, configs, names = job; t = time.time()
    try:
        import bench2 as X
        key = case['layout'], case.get('block', 'std')
        if key not in _S:
            _S.clear(); _S[key] = X.Station(*key)
        trial = X.Trial(_S[key], case); pol = table(configs)
        row = dict(case=case, status='excluded' if trial.excluded else 'ok', before=trial.before, initial=trial.initial, injected=trial.injected, arms={})
        for n in names:
            row['arms'][n], _ = trial.run(n, pol[n])
        assert X.B.score(trial.env) == trial.initial, 'a policy changed the shared starting state'
    except Exception as exc:                                     # logged, never dropped
        row = dict(case=case, status='error', error=f'{type(exc).__name__}: {exc}', where=traceback.format_exc().strip().splitlines()[-3:])
    row['wall_s'] = round(time.time()-t, 3)
    return row


def execute(cases, configs, names, ledger, workers=7):
    done = set()
    if ledger.exists():
        good = [l for l in ledger.read_text().splitlines(keepends=True) if l.endswith('\n')]
        ledger.write_text(''.join(good)); done = {json.loads(l)['case']['id'] for l in good}
    todo = sorted((c for c in cases if c['id'] not in done), key=lambda c: (c['layout'], c.get('block', 'std'), c['id']))
    # Append per row. A file left empty for a few seconds was swapped for a new one by something on this computer.
    with mp.get_context('spawn').Pool(workers) as pool:
        for k, row in enumerate(pool.imap_unordered(one, [(c, configs, names) for c in todo], chunksize=8), 1):
            with ledger.open('a') as log: log.write(json.dumps(row, allow_nan=False)+'\n')
            if k % 200 == 0: print(k, 'of', len(todo), flush=True)
    if len(ledger.read_text().splitlines()) != len(done)+len(todo): raise RuntimeError('rows are missing from the ledger')
    return len(done), len(todo)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('out', type=Path); p.add_argument('--workers', type=int, default=7)
    a = p.parse_args(); plan = json.loads((a.out/'plan.json').read_text())
    for f, h in plan['files'].items():
        if hashlib.sha256((HERE.parent/f).read_bytes()).hexdigest() != h: raise SystemExit(f'{f} changed after the plan was frozen')
    t = time.time(); skipped, ran = execute(plan['cases'], plan['configs'], plan['policies'], a.out/'ledger.jsonl', a.workers)
    print(f'{ran} states run, {skipped} already present, {time.time()-t:.0f} s')
