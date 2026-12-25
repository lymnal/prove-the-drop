"""Load the scene Cyberwave exported, unchanged, into local MuJoCo so rehearse.py can play the plan on it.

Only names change in memory (item ids become the names the stand-in uses). `tweak` edits the compiled model, for what-if tests.
"""
import json
import hashlib
from pathlib import Path
from types import SimpleNamespace as NS
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import numpy as np
import bench as B
from bench import mj
import kin
HERE = Path(__file__).resolve().parent
VIEWS = dict(study="the study's plain renderer", mujoco="MuJoCo's own renderer, default light")


def newest():
    found = sorted((HERE/'setup').glob('*/scene.zip'))
    if not found:
        raise SystemExit('no exported scene in setup/. Run stage1.sh first')
    return found[-1]


def read(path):
    path = Path(path); digest = hashlib.sha256(path.read_bytes()).hexdigest()
    noted = path.with_name('export.json')
    if noted.exists() and digest not in noted.read_text():
        raise SystemExit(f'{path.name} is not the file that was downloaded')
    with ZipFile(path) as z:
        xml, assets = z.read('mujoco_scene.xml'), {Path(n).name: z.read(n) for n in z.namelist() if n.startswith('assets/') and not n.endswith('/')}
    root = ET.fromstring(xml)
    joints = [j.get('name') for j in root.iter('joint') if (j.get('name') or '')[-4:-1] == '___']
    new = {n: kin.NAMES[int(n[-1])-1] for n in joints}
    for e in [*root.iter('joint'), *root.find('actuator')]:
        for k in ('name', 'joint'):
            if e.get(k) in new:
                e.set(k, new[e.get(k)])
    for b in root.iter('body'):
        free = [j for j in b.findall('joint') if j.get('type') == 'free']
        if free:
            b.set('name', 'block'); free[0].set('name', 'block_free')
        elif b.get('name', '').endswith('__gripper'):
            for c in root.find('contact'):
                for k in ('body1', 'body2'):
                    if c.get(k) == b.get('name'):
                        c.set(k, 'gripper')
            b.set('name', 'gripper')
    root.find('compiler').attrib.pop('assetdir', None)
    return mj.MjModel.from_xml_string(ET.tostring(root, encoding='unicode'), assets), digest


class Pictures:
    """Views from the exported cameras. The hosted picture style is unknown until the trial run, so two styles are tried."""

    def __init__(self, m, style):
        self.m, self.style = m, style
        d = mj.MjData(m); mj.mj_forward(m, d); want = kin.scene()['cameras']
        self.cam = {v: int(np.argmin(np.linalg.norm(d.cam_xpos-want[v]['position_m'], axis=1))) for v in want}
        if style == 'mujoco':
            m.vis.global_.offwidth, m.vis.global_.offheight = 720, 480
            self.r = mj.Renderer(m, 480, 720)
        else:
            hidden = [i for i in range(m.ngeom) if m.geom_type[i] == mj.mjtGeom.mjGEOM_PLANE]
            old = m.geom_group.copy(); m.geom_group[hidden] = 3
            self.plain = B.Cameras.__new__(B.Cameras); keep, B.cpu.compile_renderer = B.cpu.compile_renderer, B.load_renderer
            try:
                B.cpu.Cameras.__init__(self.plain, m)
            finally:
                B.cpu.compile_renderer = keep; m.geom_group[:] = old
            self.plain.pose = {}
            for v, c in self.cam.items():
                R = d.cam_xmat[c].reshape(3, 3).T.copy(); R[-1] *= -1
                self.plain.pose[v] = (np.r_[R.ravel(), d.cam_xpos[c]], float(m.cam_fovy[c]))

    def shot(self, d, view):
        if self.style == 'mujoco':
            self.r.update_scene(d, camera=self.cam[view]); return self.r.render().copy()
        return self.plain.shot(d, view)


def light(m, k):
    m.vis.headlight.ambient[:] *= k; m.vis.headlight.diffuse[:] *= k


def station(path=None, style='study', tweak=None):
    m, digest = read(path or newest())
    if tweak:
        tweak(m)
    return NS(model=m, cam=Pictures(m, style), digest=digest, style=style)
