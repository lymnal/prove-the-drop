"""Rebuild per-frame readouts for the five saved clips and render the new blind-spot pair.

Saved clips: re-simulated with the original code, checked equal to the frozen ledger, then measured frame by
frame on clean renders. The images themselves are the original ones, taken from the original page.
    python clips.py CASE_ID        (a holdout state for the blind-spot pair)
"""
import base64, hashlib, io, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'study'))
import numpy as np
from PIL import Image
import bench as B, policies as P
from evidence import _measure
import transfer as T
import validate_catalog as V


def readout(s, trace):
    d = B.mj.MjData(s.model); out = []
    for q in trace[::10]:
        d.qpos[:] = q; B.mj.mj_forward(s.model, d)
        m = _measure(Image.fromarray(s.cam.shot(d, 'side')))
        g = d.body('gripper'); z = (g.xpos+g.xmat.reshape(3, 3)@B.GRASP_POINT)[2]
        out.append([None if m is None else m[5], round(1000*float(z), 2), round(float(d.joint('gripper').qpos[0]), 3)])
    return out


def main(ident):
    s = B.Station('B'); frozen = [json.loads(l) for l in (HERE.parent/'catalog/source/catalog_run/ledger.jsonl').read_text().splitlines()]
    out = dict(readouts={}, spot={}, images={})
    cam = V.tr.ex.Cameras(s.model)
    for i, pol in ((5, 'return'), (182, 'return'), (182, 'blind'), (222, 'return'), (222, 'blind')):
        row = frozen[i-1]; s.set_trays((0, 0))
        e, first = T.state(s.model, cam, row['case']); trace = []
        a = T.play(e, cam, row['case'], first, pol, trace)
        assert first == row['first'] and a == row['arms'][pol], (i, pol)
        out['readouts'][f'{i}_{pol}'] = readout(s, trace)
    case = next(c for c in json.loads((HERE.parent/'holdout/plan.json').read_text())['cases'] if c['id'] == ident)
    ledger = {r['case']['id']: r for r in map(json.loads, (HERE.parent/'holdout/ledger.jsonl').read_text().splitlines())}[ident]
    cfg = P.Config(**json.loads((HERE.parent/'study/candidate.json').read_text()))
    t = B.Trial(s, case)
    for name, f in (('lift_return', P.lift_return), ('candidate', lambda a, b, c: P.adaptive(a, b, c, cfg))):
        trace = []; a, _ = t.run(name, f, trace); assert a == ledger['arms'][name]
        d = B.mj.MjData(s.model); views = dict(side=[], desk=[])
        for q in trace[::10]:
            d.qpos[:] = q; B.mj.mj_forward(s.model, d)
            for v in views:
                im = cam.render(d, v, scale=3 if v == 'side' else 1)
                if v == 'side': im = im[381:813, 315:1035]
                b = io.BytesIO(); Image.fromarray(im).save(b, 'WEBP', quality=82, method=6); h = hashlib.sha256(b.getvalue()).hexdigest()
                out['images'][h] = base64.b64encode(b.getvalue()).decode(); views[v].append(h)
        out['spot'][name] = dict(trial=ident, policy=name, a=a, views=views, readout=readout(s, trace), frames=len(trace[::10]))
    out['spot_case'] = case
    (HERE/'clips.json').write_text(json.dumps(out))
    for k, r in out['readouts'].items(): print(k, len(r), 'start', r[0], 'at 0.90', r[18], 'at 2.10', r[42] if len(r) > 42 else None, 'end', r[-1])
    for k, c in out['spot'].items(): print(k, c['frames'], c['a']['verdict'], c['a']['wrong'], 'at 2.10', c['readout'][42], 'end', c['readout'][-1])


if __name__ == '__main__': main(int(sys.argv[1]))
