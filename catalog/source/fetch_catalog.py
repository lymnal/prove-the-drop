"""Install only the exact, pinned public URDF, from an existing file or public GitHub."""
import argparse, json, hashlib, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PIN = json.loads((ROOT/'catalog_sources.json').read_text())
URI = 'https://raw.githubusercontent.com/{repo}/{commit}/{path}'.format(**PIN)
DEST = ROOT/'model'/'CybModSO101.urdf'

def check(data):
    if hashlib.sha256(data).hexdigest() != PIN['urdf']:
        raise ValueError('URDF hash mismatch. No files changed.')
    if hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest() != PIN['blob']:
        raise ValueError('Git blob mismatch. No files changed.')

def install(source=None, dest=DEST):
    if source:
        data=Path(source).read_bytes()
    elif dest.exists():
        data=dest.read_bytes()
    else:
        with urllib.request.urlopen(URI,timeout=30) as f:
            data=f.read(1_000_000)
    check(data)
    if dest.exists():
        check(dest.read_bytes())
    else:
        with dest.open('xb') as f:
            f.write(data)
    return dest

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,help='Use a local copy and do not download anything')
    print('Verified',install(parser.parse_args().source).name,'at',PIN['commit'])
