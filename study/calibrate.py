"""Station calibration from known placements (its own seeds, never used for evaluation).

    python calibrate.py B|C
"""
import json
import sys
import numpy as np
import bench as B
from PIL import Image
from evidence import _measure
from pick_place import JOINTS

SEED = 90210


def project(pose, fov, p):
    R, eye = np.asarray(pose[:9]).reshape(3, 3), np.asarray(pose[9:12])
    v = R@(np.asarray(p)-eye)
    f = 240/np.tan(np.deg2rad(fov*.5))
    return 359.5+f*v[0]/v[2], 239.5-f*v[1]/v[2]


def main(name):
    s = B.Station(name)
    rng = np.random.default_rng(SEED)
    out = dict(name=name, desk={}, side={}, centers={k: v.tolist() for k, v in s.nominal.items()}, corner={}, patches={}, top={}, bottom={})
    d = B.mj.MjData(s.model); B.mj.mj_forward(s.model, d)
    # Registration mark: the red tray corner nearest each camera, at desk level.
    for view, sign in (('desk', (1, -1)), ('side', (1, -1))):
        c = s.nominal['red_tray']+np.array(sign)*[.054, .049]
        if name == 'B':
            out['corner'][view] = {'desk': (344, 441), 'side': (148, 288)}[view]
        else:
            x, y = project(*s.cam.pose[view], [*c, 0.])
            out['corner'][view] = (int(round(x)), int(round(y)))
        x, y = out['corner'][view]
        img = s.cam.shot(d, view)
        out['patches'][view] = img[y-12:y+12, x-12:x+12].tolist()
    lifts = []
    for target in s.nominal:
        dk, sd, tops, bottoms = [], [], [], []
        for i in range(12):
            case = dict(kind='parked_low', family='park', target=target, color=['orange', 'blue'][i % 2],
                        seed=int(rng.integers(2**31)), offset=rng.uniform([-11, -16, -11], [11, 16, 11]).tolist(),
                        z=float(rng.uniform(25.9, 27.2)), tau=.01)
            B.hf.LOW_Z = case['z']/1000
            cls = type('A', (B.Arm,), dict(nominal=s.nominal))
            e = B.ex.setup(s.model, case, cls); B.ex.perform(e)
            if not B.score(e)['success']:
                raise RuntimeError('calibration placement failed')
            B.mj.mj_forward(s.model, e.data)
            a, b = (_measure(Image.fromarray(s.cam.shot(e.data, v))) for v in ('desk', 'side'))
            dk.append(a[1:3]); sd.append(b[1]); tops.append(b[5]); bottoms.append(b[6])
            e.data.joint('block_free').qpos[2] += .030        # px per mm of vertical motion
            B.mj.mj_forward(s.model, e.data)
            lifts.append((b[5]-_measure(Image.fromarray(s.cam.shot(e.data, 'side')))[5])/30)
        out['desk'][target] = tuple(float(x) for x in np.round(np.median(dk, 0)))
        out['side'][target] = float(np.round(np.median(sd)))
        out['top'][target], out['bottom'][target] = float(np.median(tops)), float(np.median(bottoms))
        print(target, 'spread: desk', np.ptp(dk, axis=0), 'side x', np.ptp(sd), 'top', np.ptp(tops), 'bottom', np.ptp(bottoms))
    px = float(np.median(lifts))
    base = px if name == 'B' else json.loads((B.HERE/'calibration_B.json').read_text())['px_per_mm']
    measured = dict(out)
    if name == 'B':
        # Station B keeps the constants of the frozen study, so results stay comparable.
        # The measured values are printed for the audit.
        out.update(desk={'red_tray': (332, 378), 'green_tray': (451, 289)}, side={'red_tray': 225, 'green_tray': 495},
                   top=dict.fromkeys(s.nominal, 231.), bottom=dict.fromkeys(s.nominal, 251.))
    out['scale'] = round(px/base, 4)
    print(json.dumps({k: v for k, v in measured.items() if k != 'patches'}), 'px/mm', px)
    return out, px


if __name__ == '__main__':
    out, px = main(sys.argv[1])
    path = B.HERE/f'calibration_{sys.argv[1]}.json'
    path.write_text(json.dumps(dict(out, px_per_mm=px)))
