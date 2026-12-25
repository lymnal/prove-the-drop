"""Replay all 240 frozen cases through the new bench and compare with the frozen ledger."""
import json
import sys
import tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import run

FROZEN = HERE.parents[0]/'catalog/source/catalog_run/ledger.jsonl'
MAP = dict(static='static', blind='blind', stop_high='stop_high', lift_return='return')


def compare():
    rows = [json.loads(l) for l in FROZEN.read_text().splitlines()]
    cases = [dict(r['case'], layout='B', family=r['case']['condition'], sensor='legacy') for r in rows]
    with tempfile.TemporaryDirectory() as d:
        led = Path(d)/'l.jsonl'
        run.execute(cases, {}, list(MAP), led)
        new = {r['case']['id']: r for r in map(json.loads, led.read_text().splitlines())}
    diffs, checked, worst = [], 0, 0.
    for r in rows:
        n = new[r['case']['id']]
        if n['status'] != 'ok':
            diffs.append((r['case']['id'], n)); continue
        for a, b in MAP.items():
            x, y = n['arms'][a], r['arms'][b]
            for k in ('verdict', 'verified', 'wrong', 'supported', 'bond', 'seconds', 'physics'):
                checked += 1
                if x[k] != y[k]:
                    diffs.append((r['case']['id'], a, k, x[k], y[k]))
            obs = [r['first'], *y['observations']]
            if len(obs) != len(x['readings']):
                diffs.append((r['case']['id'], a, 'count')); continue
            for p, q in zip(x['readings'], obs):
                for k in ('camera', 'decision', 'reason', 'top'):
                    checked += 1
                    if p[k] != q[k]:
                        diffs.append((r['case']['id'], a, k, p[k], q[k]))
                worst = max(worst, abs(p['z']-q['z']), abs(p['jaw']-q['angle']))
    return checked, diffs, worst


if __name__ == '__main__':
    checked, diffs, worst = compare()
    print(json.dumps(dict(cases=240, fields=checked, differences=len(diffs), max_z_or_jaw_difference=worst)))
    print(diffs[:10])
    sys.exit(bool(diffs) or worst > 2e-6)
