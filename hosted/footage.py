"""Redraws a hosted run from its recorded joint and block positions, through the exported scene and its cameras.

This is a replay, not camera footage: Cyberwave returned still pictures. The block's rotation was not reported, so it is drawn level.
    ../.venv/bin/python footage.py evidence_v2/run_2 side 1798166393.3 compare.png     one frame
"""
import json
import sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE), str(HERE.parent/'study')) if p not in sys.path]
import exported                                        # noqa: E402
import kin                                             # noqa: E402
from bench import mj                                   # noqa: E402


def rows(f):
    return [json.loads(l) for l in Path(f).read_text().splitlines()]


class Replay:
    def __init__(self, folder, size=(900, 600)):
        f = Path(folder); self.info = json.loads((f/'run.json').read_text()); self.folder = f
        j, b = rows(f/'joints.jsonl'), rows(f/'block.jsonl')
        self.jt = np.array([r['message']['timestamp'] for r in j]); self.jq = np.array([[r['message']['positions'][f'_{k}'] for k in range(1, 7)] for r in j])
        self.bt = np.array([r['message']['timestamp'] for r in b]); self.bp = np.array([[r['message']['position'][k] for k in 'xyz'] for r in b])
        self.lag = float(np.median([r['rx']-r['message']['timestamp'] for r in j]))
        self.looks, self.sent = rows(f/'looks.jsonl'), rows(f/'commands.jsonl')
        self.m, _ = exported.read(exported.newest()); m = self.m; self.d = mj.MjData(m); mj.mj_forward(m, self.d)
        want = kin.scene()['cameras']; self.cam = {v: int(np.argmin(np.linalg.norm(self.d.cam_xpos-want[v]['position_m'], axis=1))) for v in want}
        m.vis.global_.offwidth, m.vis.global_.offheight = size; m.vis.quality.offsamples = 8
        h = m.vis.headlight; h.ambient[:], h.diffuse[:], h.specular[:] = .5, .4, 0      # closest match to the hosted pictures: 0.7 of 255 on average
        self.q = [m.joint(n).qposadr[0] for n in kin.NAMES]; self.b = m.joint('block_free').qposadr[0]
        self.r = mj.Renderer(m, size[1], size[0])

    def block_z(self, t):
        return float(np.interp(t, self.bt, self.bp[:, 2]))

    def frame(self, t, view):
        d = self.d
        d.qpos[self.q] = [np.interp(t, self.jt, self.jq[:, k]) for k in range(6)]
        d.qpos[self.b:self.b+7] = [*(np.interp(t, self.bt, self.bp[:, k]) for k in range(3)), 1, 0, 0, 0]
        mj.mj_forward(self.m, d); self.r.update_scene(d, camera=self.cam[view]); return self.r.render().copy()


if __name__ == '__main__':
    from PIL import Image
    folder, view, t, out = sys.argv[1:]
    Image.fromarray(Replay(folder).frame(float(t), view)).save(out)
