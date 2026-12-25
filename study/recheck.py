"""Check the frozen plan, its file hashes and the published analysis. With a folder, also compare a rerun with the ledger.

    python recheck.py [RERUN_DIR]
"""
import hashlib, json, shutil, sys, tempfile
from pathlib import Path
import analyze, analyze_logspace
H = Path(__file__).resolve().parents[1]/'holdout'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rows(folder):
    r = [json.loads(l) for l in (Path(folder)/'ledger.jsonl').read_text().splitlines()]
    for x in r: x.pop('wall_s')
    return sorted(r, key=lambda x: x['case']['id'])


assert sha(H/'plan.json') == (H/'plan.sha256').read_text().split()[0], 'plan changed'
for f, h in json.loads((H/'plan.json').read_text())['files'].items(): assert sha(H.parent/'study'/f) == h, f+' changed'
if len(sys.argv) > 1:
    a, b = rows(H), rows(sys.argv[1]); bad = [x['case']['id'] for x, y in zip(a, b) if x != y]
    print(f'{len(b)} rerun states, {len(b)-len(bad)} identical to the ledger, different ids {bad[:20]}'); sys.exit(bool(bad) or len(a) != len(b))
saved = (H/'analysis.json').read_text()
analyze.binom_cdf = analyze_logspace.binom_cdf
with tempfile.TemporaryDirectory() as t:
    for f in ('plan.json', 'ledger.jsonl'): shutil.copy(H/f, t)
    new = analyze.main(Path(t)); again = (Path(t)/'analysis.json').read_text()
assert json.loads(again) == json.loads(saved), 'analysis differs'
print('plan, 9 file hashes and the published analysis are identical when recomputed. Gates:', all(new['decision']['gates'].values()))
