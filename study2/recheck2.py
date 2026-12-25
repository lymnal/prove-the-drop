"""Check the second frozen plan, its file hashes and its published analysis. With a folder, compare a rerun with the ledger.

    python recheck2.py [RERUN_DIR]
"""
import hashlib, json, shutil, sys, tempfile
from pathlib import Path
import analyze2
R = Path(__file__).resolve().parents[1]; H = R/'holdout2'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rows(folder):
    r = [json.loads(l) for l in (Path(folder)/'ledger.jsonl').read_text().splitlines()]
    for x in r: x.pop('wall_s')
    return sorted(r, key=lambda x: x['case']['id'])


assert sha(H/'plan.json') == (H/'plan.sha256').read_text().split()[0], 'plan changed'
files = json.loads((H/'plan.json').read_text())['files']
for f, h in files.items(): assert sha(R/f) == h, f+' changed'
if len(sys.argv) > 1:
    a, b = rows(H), rows(sys.argv[1]); bad = [x['case']['id'] for x, y in zip(a, b) if x != y]
    print(f'{len(b)} rerun states, {len(b)-len(bad)} identical to the ledger, different ids {bad[:20]}'); sys.exit(bool(bad) or len(a) != len(b))
with tempfile.TemporaryDirectory() as t:
    for f in ('plan.json', 'ledger.jsonl'): shutil.copy(H/f, t)
    analyze2.main(Path(t)); again = json.loads((Path(t)/'analysis.json').read_text())
assert again == json.loads((H/'analysis.json').read_text()), 'analysis differs'
print(f'plan, {len(files)} file hashes and the published analysis are identical when recomputed. Q1:', again['answers']['Q1_partial_retreat']['overall'])
