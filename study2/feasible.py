"""Can the arm place each block in each layout and reach the lift heights? No verdicts are read. Run before freezing."""
import collections, json, sys
from pathlib import Path
import bench2, design2, run2
if __name__ == '__main__':
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    rival = json.loads((bench2.HERE/'rival.json').read_text()); cand = json.loads((bench2.FROZEN/'candidate.json').read_text())
    run2.execute(design2.build('pilot2', 10, 1, 0), dict(candidate=['lift', cand], partial=['partial', rival]), ['candidate', 'partial'], out/'ledger.jsonl')
    c = collections.defaultdict(collections.Counter)
    for r in map(json.loads, (out/'ledger.jsonl').read_text().splitlines()):
        k = c[r['case']['layout'], r['case']['block']]; k[r['status']] += 1
        if r['status'] == 'error': print(r['error'], r['where'])
        else:
            k['placed'] += r['before']['success']; k['refused'] += sum(bool(a['refused']) for a in r['arms'].values()); k['needs_placed'] += r['case']['family'] != 'jaw'
            k['first look sees a resting block'] += r['case']['family'] == 'park' and r['arms']['candidate']['readings'][0]['camera'] == 'done'; k['park'] += r['case']['family'] == 'park'
    for k in sorted(c): print(k, dict(c[k]))
