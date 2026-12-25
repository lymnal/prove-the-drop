"""Compare a downloaded Cyberwave scene with scene.json. Local MuJoCo only.

  ../.venv/bin/python check_export.py setup/<time>/scene.zip
"""
import json
import sys
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import mujoco
import numpy as np

HERE = Path(__file__).resolve().parent
MM, DEG = .5, .25                                   # allowed error; the 52 mm check needs about 1 mm


def load(archive):
    with tempfile.TemporaryDirectory() as d, ZipFile(archive) as z:
        for n in z.namelist():
            if PurePosixPath(n).is_absolute() or '..' in PurePosixPath(n).parts:
                raise ValueError(f'unsafe path in the archive: {n}')
        z.extractall(d)
        return mujoco.MjModel.from_xml_path(str(Path(d)/'mujoco_scene.xml'))


def compare(m, scene):
    """List of (what, found, wanted, ok)."""
    d = mujoco.MjData(m); mujoco.mj_forward(m, d); rows = []
    row = lambda what, found, want, ok: rows.append((what, found, want, bool(ok)))
    mm = lambda p: '('+', '.join(f'{1000*v:.1f}' for v in p)+') mm'
    turn = lambda A, B: np.degrees(np.arccos(np.clip((np.trace(A.T@B)-1)/2, -1, 1)))
    near = lambda a, b: np.abs(np.asarray(a)-b).max()*1000 <= MM
    solid = lambda g: m.geom_contype[g] or m.geom_conaffinity[g]

    free = [j for j in range(m.njnt) if m.jnt_type[j] == mujoco.mjtJoint.mjJNT_FREE]
    row('loose objects', len(free), 1, len(free) == 1)
    block = m.jnt_bodyid[free[0]] if len(free) == 1 else None
    if block is not None:
        want, shapes = scene['block'], [g for g in range(m.ngeom) if m.geom_bodyid[g] == block and solid(g)]
        row('block position', mm(d.xpos[block]), mm(want['position_m']), near(d.xpos[block], want['position_m']))
        row('block mass', f'{1000*m.body_mass[block]:.1f} g', f"{1000*want['mass_kg']:.1f} g", abs(m.body_mass[block]-want['mass_kg']) < .0005)
        size = _extent(m, d, shapes) if shapes else None
        row('block size', mm(size[1]-size[0]) if shapes else 'no solid shape', mm(want['size_m']), shapes and near(size[1]-size[0], want['size_m']))
        grip = sorted({round(float(m.geom_friction[g, 0]), 3) for g in shapes})
        row('block friction', grip, want['friction'], grip == [want['friction']])

    want = scene['tray']; low = np.array(want['position_m'])-[want['outer_m'][0]/2, want['outer_m'][1]/2, 0]; high = low+want['outer_m']
    walls = []
    for b in range(1, m.nbody):
        shapes = [g for g in range(m.ngeom) if m.geom_bodyid[g] == b and solid(g) and m.geom_type[g] != mujoco.mjtGeom.mjGEOM_PLANE]
        if b != block and shapes and near(_extent(m, d, shapes), [low, high]):
            walls = shapes
    row('tray outside', 'matches' if walls else 'not found', 'matches', walls)
    if walls:
        row('tray is hollow', f'{len(walls)} shapes', 'open top', len(walls) >= 5)
        grip = sorted({round(float(m.geom_friction[g, 0]), 3) for g in walls})
        row('tray friction', grip, want['friction'], grip == [want['friction']])

    hinges = [j for j in range(m.njnt) if m.jnt_type[j] == mujoco.mjtJoint.mjJNT_HINGE]
    row('robot joints', len(hinges), 6, len(hinges) == 6); row('robot motors', m.nu, 6, m.nu == 6)
    if hinges:
        from kin import _spin, arm as public_arm
        a = public_arm(scene); _, _, _, xyz, rot, axis = a.chain[0]
        first = min(hinges, key=lambda j: m.jnt_bodyid[j]); base = m.body_parentid[m.jnt_bodyid[first]]
        row('robot first joint', mm(d.xanchor[first]), mm(a.t+a.R@xyz), near(d.xanchor[first], a.t+a.R@xyz))
        aim = turn(d.xmat[m.jnt_bodyid[first]].reshape(3, 3)@_spin(m.jnt_axis[first], -d.qpos[m.jnt_qposadr[first]]), a.R@rot)
        row('robot direction', f'{aim:.2f} deg off', f'under {DEG}', aim <= DEG)
        row('robot base is fixed', m.body_dofnum[base] == 0, True, m.body_dofnum[base] == 0)

    for name, want in scene['cameras'].items():
        if not m.ncam:
            row(f'{name} camera', 'none', 'one', False); continue
        R = np.column_stack([want['right'], want['up'], -np.array(want['forward'])])
        c = min(range(m.ncam), key=lambda i: np.linalg.norm(d.cam_xpos[i]-want['position_m']))
        off = turn(d.cam_xmat[c].reshape(3, 3), R)
        row(f'{name} camera position', mm(d.cam_xpos[c]), mm(want['position_m']), near(d.cam_xpos[c], want['position_m']))
        row(f'{name} camera direction', f'{off:.2f} deg off', f'under {DEG}', off <= DEG)
        row(f'{name} camera view', f'{m.cam_fovy[c]:.2f} deg', f"{want['fovy_deg']:.2f} deg", abs(m.cam_fovy[c]-want['fovy_deg']) < .05)
    return rows


def _extent(m, d, shapes):
    points = []
    for g in shapes:
        c, h = m.geom_aabb[g, :3], m.geom_aabb[g, 3:]
        for s in np.ndindex(2, 2, 2):
            points.append(d.geom_xpos[g]+d.geom_xmat[g].reshape(3, 3)@(c+h*(2*np.array(s)-1)))
    return np.array([np.min(points, 0), np.max(points, 0)])


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    rows = compare(load(sys.argv[1]), json.loads((HERE/'scene.json').read_text()))
    for what, found, want, ok in rows:
        print(f'{"ok    " if ok else "DIFFER"} {what:<24} {found!s:<34} wanted {want}')
    bad = sum(not r[3] for r in rows)
    print(f'{len(rows)-bad} of {len(rows)} match'); raise SystemExit(bool(bad))
