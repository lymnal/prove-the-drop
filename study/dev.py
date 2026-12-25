"""Development only. Compares candidate variants on dev/pilot seeds. Never touches the holdout seed."""
import collections, json, sys, time
from pathlib import Path
import design, run
CONFIGS = json.loads(Path(sys.argv[2]).read_text())
split, n, sec = sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
assert split != 'holdout'


def table(rows, names):
    for n in names:
        a = [r['arms'][n] for r in rows]
        if not a: continue
        print(f"{n:14s} n={len(a):4d} ver={sum(x['verified'] for x in a):4d} false={sum(x['wrong'] for x in a):3d} sup={sum(x['supported'] for x in a):4d} "
              f"rev={sum(x['verdict']=='review' for x in a):4d} miss={sum(x['verdict']=='miss' for x in a):4d} t={sum(x['seconds'] for x in a)/len(a):.3f} max={max(x['seconds'] for x in a):.2f}")


if __name__ == '__main__':
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    names = [*run.policies({}), *CONFIGS]
    t = time.time(); run.execute(design.build(split, n, sec), CONFIGS, names, out/'ledger.jsonl')
    rows = [json.loads(l) for l in (out/'ledger.jsonl').read_text().splitlines()]
    print(collections.Counter((r['case']['family'], r['status']) for r in rows), round(time.time()-t), 's')
    for r in rows:
        if r['status'] == 'error': print(r['error'], r['where'])
    ok = [r for r in rows if r['status'] == 'ok']
    P = [r for r in ok if r['case']['family'] in design.PRIMARY]
    print('PRIMARY'); table(P, names)
    for f in (*design.PRIMARY, *design.SECONDARY):
        print(f.upper()); table([r for r in ok if r['case']['family'] == f], names)
