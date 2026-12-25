"""Which grip survives a slippery solver? Small lift, back down, then the 52 mm lift with the jaw kept shut, on the exported scene."""
import itertools
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(H), str(H/'tests'), str(H.parent/'study')]
PHYSICS = {'as exported, 5 ms': dict(timestep=.005), 'no noslip, 5 ms': dict(timestep=.005, noslip_iterations=0), 'friction x 0.6, 5 ms': dict(timestep=.005, friction=.6)}


def one(a):
    phys, z, dx, jaw, slow = a
    import bench as B, exported, kin, mujoco as mj
    from pick_place import solve_pose
    ref = B.Station('B'); x, y = ref.nominal['red_tray']; seed = np.array([0, -.8, .45, 1.3, 0.]); kd = mj.MjData(ref.model)
    pose = lambda h: solve_pose(ref.model, kd, np.array([x+dx, y, h]), seed)
    s = exported.station(); m = s.model; d = mj.MjData(m); p = dict(PHYSICS[phys]); f = p.pop('friction', 1.)
    for k, v in p.items():
        setattr(m.opt, k, v)
    m.geom_friction[:, 0] *= f
    u = [m.actuator(n).id for n in kin.NAMES]; q = [m.joint(n).qposadr[0] for n in kin.NAMES]; tool = kin.arm().tool
    P = dict(high=np.array(json.loads((H/'motion.json').read_text())['poses']['high']), hover=pose(.074), grasp=pose(z), small=pose(z+.03), test=pose(z+.052))
    plan = [('high', .55, 2.5), ('hover', .55, 2.), ('grasp', .55, 1.5), ('grasp', .55, .6), ('grasp', jaw, 1.), ('grasp', jaw, .8), ('small', jaw, 1.2*slow), ('small', jaw, 4.), ('grasp', jaw, 1.2*slow),
            ('grasp', jaw, 2.), ('test', jaw, 1.5*slow), ('test', jaw, 6.)]
    here, pushes, marks = np.array([*d.qpos[q]]), 0., {}
    for i, (name, j, sec) in enumerate(plan):
        goal, n = np.array([*P[name], j]), max(1, round(sec*20))
        for k in range(1, n+1):
            w = k/n; d.ctrl[u] = here+(goal-here)*w*w*(3-2*w); end = d.time+.05
            while d.time < end-1e-9:
                mj.mj_step(m, d)
                if i < 4:
                    pushes = max([pushes]+[np.linalg.norm(d.efc_force[c.efc_address:c.efc_address+4]) for c in d.contact if c.efc_address >= 0 and (names(m, c) & {'gripper', 'jaw'}) and 'tray' in names(m, c)])
        here = goal; marks[i] = 1000*(d.body('block').xpos[2]-tool(d.qpos[q[:5]])[2])
    return a, marks[7]-marks[5], marks[11]-marks[9], 1000*d.body('block').xpos[2]-20.9, pushes


def names(m, c):
    return {next((k for k in ('gripper', 'jaw', 'tray', 'block') if k in m.body(m.geom_bodyid[g]).name), '') for g in (c.geom1, c.geom2)}


if __name__ == '__main__':
    jobs = list(itertools.product(PHYSICS, (.021, .024, .027), (-.006, -.004), (-.12, .06), (1, 2)))
    with ProcessPoolExecutor(6) as ex:
        for (ph, z, dx, jaw, slow), a, b, rise, push in ex.map(one, jobs):
            print(f'{ph:22} z {1000*z:.0f} dx {1000*dx:+.0f} jaw {jaw:+.2f} slow x{slow}  slip small {a:+6.1f} test {b:+6.1f} mm  final rise {rise:5.1f} mm  tray push {push:4.1f}')
