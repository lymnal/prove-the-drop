"""Make the camera calibration from the trial run. Once: an existing file is never replaced.

    python calibrate.py evidence/trial calibration_hosted.json
"""
import json
import sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check as C                                      # noqa: E402
import kin                                             # noqa: E402
from runner import decode, sha                         # noqa: E402
from verify import height, rows                        # noqa: E402

STUDY_PX_PER_MM = json.loads((HERE.parent/'study'/'calibration_B.json').read_text())['px_per_mm']

BLUE, MAX_GAIN = 150., 6.              # the study's colour rule needs blue above 100, on the faces that catch the light


def exposure(im, at):
    """Brightness factor for one camera, from the block's own pixels at its known place. Hue is what counts, so any light level works."""
    u, w = (int(round(k)) for k in at)
    r, g, b = im[max(w-16, 0):w+17, max(u-16, 0):u+17].reshape(-1, 3).astype(float).T
    ours = b[(b > 15) & (b > 1.6*r) & (b > 1.25*g)]
    if len(ours) < 60:
        raise SystemExit('the block was not found where the simulator says it is')
    k = max(1., BLUE/np.median(ours))
    if k > MAX_GAIN:
        raise SystemExit(f'the pictures are too dark to use (they need {k:.1f} times the light)')
    return round(float(k), 3)


def main(folder, out):
    folder, out = Path(folder), Path(out)
    if out.exists():
        raise SystemExit(f'{out.name} exists. The calibration is set once')
    info, looks, block, spec = json.loads((folder/'run.json').read_text()), rows(folder/'looks.jsonl'), rows(folder/'block.jsonl'), kin.scene()
    if info['status'] != 'finished' or len(looks) != 4:
        raise SystemExit('the trial did not finish')
    lifted, rest, top, _ = looks
    raw = lambda l, v: decode((folder/l['pictures'][v]).read_bytes())
    where = [r for r in block if r['rx'] <= rest['now']]
    if not where:
        raise SystemExit('no block position in the trial: stop here, see the plan')
    p = where[-1]['message']['position']
    gain = {v: exposure(raw(rest, v), kin.project(spec['cameras'][v], [p['x'], p['y'], p['z']+(.012 if v == 'side' else 0.)])) for v in ('desk', 'side')}
    image = lambda l, v: C.brighten(raw(l, v), gain[v])
    see = lambda l, v: C.E._measure(C.E.Image.fromarray(image(l, v)))
    desk, side, up = see(rest, 'desk'), see(rest, 'side'), see(lifted, 'side')
    if not (desk and side and up):
        raise SystemExit('the block was not found in the trial pictures')
    a, b, c = (height(block, l['now']) for l in (lifted, rest, top))
    if None in (a, b, c):
        raise SystemExit('no block position in the trial: stop here, see the plan')
    if a-b < 20 or abs(c-b) >= 3:
        raise SystemExit(f'unexpected trial: small lift {a-b:.1f} mm, block moved {c-b:.1f} mm in the release test')
    px = (side[5]-up[5])/(a-b)
    x, y, _ = spec['tray']['position_m']
    corner, patches = {}, {}
    for v in ('desk', 'side'):
        u, w = (int(round(k)) for k in kin.project(spec['cameras'][v], [x+.054, y-.049, 0.]))
        if not (28 <= u < 692 and 28 <= w < 452):
            raise SystemExit(f'the tray corner is outside the {v} picture')
        corner[v], patches[v] = (u, w), image(rest, v)[w-12:w+12, u-12:u+12].tolist()
    z = dict(name='trial', desk=dict(red_tray=desk[1:3]), side=dict(red_tray=side[1]), top=dict(red_tray=side[5]), bottom=dict(red_tray=side[6]),
             centers=dict(red_tray=[x, y]), corner=corner, patches=patches, gain=gain, scale=round(px/STUDY_PX_PER_MM, 4), px_per_mm=px,
             edge_limit_px=round(C.CONFIG.edge_px*px/STUDY_PX_PER_MM, 2), from_trial=sha(folder/'SHA256.json'), label=info['label'])
    out.write_text(json.dumps(z)+'\n')
    for v in ('desk', 'side'):                         # the calibration has to recognise the pictures it came from
        if C.E.locate(C.E.Image.fromarray(image(rest, v)), np.array(patches[v], np.uint8), corner[v])[0] is None:
            out.unlink(); raise SystemExit(f'the {v} calibration does not recognise its own picture')
    print({k: z[k] for k in ('desk', 'side', 'top', 'bottom', 'corner', 'gain', 'scale', 'px_per_mm', 'edge_limit_px')})


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
