"""Write scene.json, motion.json and two small object descriptions. Local, needs MuJoCo.

    ../.venv/bin/python design.py
"""
import json
import sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'study'))
import bench as B                                      # noqa: E402
from bench import mj                                   # noqa: E402
from pick_place import CLOSED, solve_pose              # noqa: E402

GRASP_Z, SMALL_LIFT, TEST_LIFT = .027, .040, .052      # small lift: 30 mm left 1 mm of room after the block slipped 6 mm in trial 2
GRASP_DX = -.006                   # Cyberwave's simplified fingers are thicker: this clears the tray wall (4 to 8 mm works)


def camera(pose, fov):
    r, up, f, eye = np.asarray(pose, float).reshape(4, 3).round(6)
    return dict(position_m=eye.tolist(), forward=f.tolist(), right=r.tolist(), up=up.tolist(), fovy_deg=fov, width=720, height=480)


def box(name, size, xyz, rgba):
    g = f'<origin xyz="{xyz}"/><geometry><box size="{size}"/></geometry>'
    return f'<visual name="{name}">{g}<material name="{name}"><color rgba="{rgba}"/></material></visual><collision name="{name}">{g}</collision>'


def main():
    s = B.Station('B'); m = s.model
    x, y = s.nominal['red_tray']; gx = x+GRASP_DX
    kin, seed = mj.MjData(m), np.array([0, -.8, .45, 1.3, 0.])
    pose = lambda p: solve_pose(m, kin, np.asarray(p, float), seed).round(6).tolist()
    d = mj.MjData(m); mj.mj_forward(m, d)
    base, R = d.body('base').xpos, d.body('base').xmat.reshape(3, 3)
    g = m.geom('block_geom')
    spec = dict(
        note='Scene frame: x forward, y left, z up, floor at z = 0. Metres and radians.',
        arm=dict(asset='the-robot-studio/so101', position_m=base.round(6).tolist(), yaw_rad=round(float(np.arctan2(R[1, 0], R[0, 0])), 6), fixed=True),
        block=dict(position_m=[float(x), float(y), .021], size_m=(2*g.size).round(6).tolist(), mass_kg=.028, friction=.68, fixed=False, rgba=[.11, .42, .97, 1]),
        tray=dict(position_m=[float(x), float(y), 0.], outer_m=[.108, .098, .028], floor_m=.006, wall_m=.006, friction=.72, fixed=True, rgba=[.65, .23, .33, 1]),
        cameras=dict(desk=camera(*s.cam.pose['desk']), side=camera(*s.cam.pose['side'])))
    hover = pose([gx, y, .074])
    high = [hover[0], -1.1, .45, 1.3, hover[4]]        # raised travel pose, clear of the tray by over 6 cm on the way in
    motion = dict(
        grasp_z_m=GRASP_Z, small_lift_mm=1000*SMALL_LIFT, test_lift_mm=1000*TEST_LIFT, jaw_open=B.OPEN, jaw_closed=CLOSED, rate_hz=20,
        poses=dict(high=high, hover=hover, grasp=pose([gx, y, GRASP_Z]),
                   small=pose([gx, y, GRASP_Z+SMALL_LIFT]), test=pose([gx, y, GRASP_Z+TEST_LIFT])))
    for f, v in (('scene.json', spec), ('motion.json', motion)):
        (HERE/f).write_text(json.dumps(v, indent=1)+'\n')
    w, l, h = spec['block']['size_m']; k = .028/12
    (HERE/'scene'/'block.urdf').write_text(
        '<robot name="proof_block"><link name="block">' + box('block', f'{w} {l} {h}', '0 0 0', '0.11 0.42 0.97 1')
        + f'<inertial><mass value="0.028"/><inertia ixx="{k*(l*l+h*h):.4e}" iyy="{k*(w*w+h*h):.4e}" izz="{k*(w*w+l*l):.4e}" ixy="0" ixz="0" iyz="0"/></inertial></link></robot>\n')
    red = '0.65 0.23 0.33 1'
    parts = [('floor', '0.108 0.098 0.006', '0 0 0.003'), ('front', '0.006 0.098 0.028', '0.051 0 0.014'), ('back', '0.006 0.098 0.028', '-0.051 0 0.014'),
             ('left', '0.096 0.006 0.028', '0 0.046 0.014'), ('right', '0.096 0.006 0.028', '0 -0.046 0.014')]
    (HERE/'scene'/'tray.urdf').write_text('<robot name="proof_tray"><link name="tray">' + ''.join(box(n, a, b, red) for n, a, b in parts)
        + '<inertial><origin xyz="0 0 0.006"/><mass value="0.2"/><inertia ixx="2e-4" iyy="2e-4" izz="4e-4" ixy="0" ixz="0" iyz="0"/></inertial></link></robot>\n')
    print(json.dumps(spec, indent=1))


if __name__ == '__main__':
    main()
