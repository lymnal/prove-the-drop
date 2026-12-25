"""Fresh simulation, run as an isolated process from pod.py."""
import json, sys
from pathlib import Path
import validate_catalog as b
import judge, station, camera
source,sha,*ids=sys.argv[1:]
b.tr.ex.validate()
cases=json.loads(Path('catalog_run/plan.json').read_text())['cases']
if source=='export':
    folder=Path('..')
    tid=judge.detect(folder/'scene.zip')
    (folder/'export.json').write_text(json.dumps(dict(arm_id=tid,sha256=sha)))
    b.model=station.assemble(folder,folder)
    b.cam=camera.Cameras(b.model)
elif source=='catalog':
    camera.compile_renderer()
    b.init()
else:raise ValueError('Unknown arm')
rows=[b.trial(cases[int(i)-1]) for i in ids]
print(json.dumps(rows,allow_nan=False))
