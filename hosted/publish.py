"""Copies the hosted code and evidence for the public repository. Account and item ids are replaced, nothing else changes.

    ../.venv/bin/python publish.py OUTDIR

File hashes differ from the originals because of the replaced ids. ORIGINALS.json lists the hash of each original SHA256.json.
"""
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
CODE = ['*.py', 'README.md', 'RESULTS.txt', 'run_hosted.sh', 'scene.json', 'motion.json', 'plan.json', 'calibration_hosted.json', 'target.example.json', 'scene/*.urdf', 'tests/*.py', 'tests/run_all.sh', 'v1/*', 'v2/*', 'rehearsal/*/*', 'rehearsal/calibration.json']
UUID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')
SLUG = 'prove-the-drop'+'-sim'
sha = lambda b: hashlib.sha256(b).hexdigest()


def main(out):
    out, originals = Path(out), {}
    for f in sorted({f for p in CODE for f in HERE.glob(p) if f.is_file()}):
        to = out/f.relative_to(HERE); to.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, to)
        if f.name in ('setup_scene.py', 'publish.py'):
            to.write_text(f.read_text().replace(SLUG, 'your-workspace'))
    for run in sorted([*(HERE/'evidence').iterdir(), *(HERE/'evidence_v2').iterdir()]):
        info = json.loads((run/'run.json').read_text()); name = str(run.relative_to(HERE)); to = out/name; to.mkdir(parents=True)
        labels = {info['simulation_id']: f'simulation-{name.replace("/", "-")}', **{v: k for k, v in info['target'].items()}}
        for f in run.iterdir():
            if f.suffix == '.jpg':
                shutil.copy2(f, to/f.name)
            elif f.name != 'SHA256.json':
                s = f.read_text()
                for a, b in labels.items(): s = s.replace(a, b)
                (to/f.name).write_text(s.replace('private: contains workspace item ids', 'workspace item ids replaced for publication'))
        (to/'SHA256.json').write_text(json.dumps({f.name: sha(f.read_bytes()) for f in sorted(to.iterdir())}, indent=1)+'\n')
        originals[name] = sha((run/'SHA256.json').read_bytes())
    (out/'ORIGINALS.json').write_text(json.dumps(originals, indent=1)+'\n')
    left = [str(f) for f in out.rglob('*') if f.is_file() and f.suffix != '.jpg' and UUID.search(f.read_text())]
    if left:
        raise SystemExit(f'ids left in {left}')
    print(f'{sum(f.is_file() for f in out.rglob("*"))} hosted files, no account or item ids')


if __name__ == '__main__':
    main(sys.argv[1])
