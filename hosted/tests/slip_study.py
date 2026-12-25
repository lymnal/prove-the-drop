"""Replays the second hosted trial's commands with motor-driven joints under different solver settings, to reproduce the slip."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(H), str(H/'tests'), str(H.parent/'study')]
SETTINGS = {'file as exported (2 ms)': {}, '5 ms': dict(timestep=.005), '5 ms, no noslip': dict(timestep=.005, noslip_iterations=0), '2 ms, no noslip': dict(noslip_iterations=0),
            '5 ms, Euler': dict(timestep=.005, integrator=0), '1 ms': dict(timestep=.001), '2.5 ms': dict(timestep=.0025),
            '5 ms, elliptic': dict(timestep=.005, cone=1), '5 ms, 10 iterations': dict(timestep=.005, iterations=10), '5 ms, no noslip, 10 iterations': dict(timestep=.005, noslip_iterations=0, iterations=10)}


def replay(a):
    name, jaw, late = a
    import exported, kin, mujoco as mj
    s = exported.station(); m = s.model; d = mj.MjData(m)
    for k, v in SETTINGS[name].items():
        setattr(m.opt, k, v)
    C = [json.loads(l) for l in (H/'evidence_v2'/'trial'/'commands.jsonl').read_text().splitlines()]; t0 = C[0]['tx']
    u = [m.actuator(n).id for n in kin.NAMES]; q = [m.joint(n).qposadr[0] for n in kin.NAMES]
    ev = [(c['tx']-t0+late, [max(c['sent'][n], jaw) if n == 'gripper' else c['sent'][n] for n in kin.NAMES]) for c in C]; k = 0
    P = json.loads((H/'motion.json').read_text())['poses']; tool = kin.arm().tool; rel, z = [], []
    while d.time < 20:
        while k < len(ev) and ev[k][0] <= d.time:
            d.ctrl[u] = ev[k][1]; k += 1
        mj.mj_step(m, d)
        if 10.6 < d.time < 17.4:
            b = 1000*d.body('block').xpos; z.append(b[2]); rel.append(b[2]-1000*tool(d.qpos[q[:5]])[2])
    rel = np.array(rel)
    return f'{name:32} jaw target {jaw:+.2f} delay {1000*late:3.0f} ms  lift {z[-1]-z[0]:5.1f} mm  block in grip: range {np.ptp(rel):4.1f}, end {rel[-1]-rel[0]:+5.1f} mm'


if __name__ == '__main__':
    jobs = [(n, -.12, l) for n in SETTINGS for l in (.0, .003)]
    with ProcessPoolExecutor(8) as ex:
        print('hosted trial 2                   jaw target -0.12              lift  21.4 mm  block in grip: range  8.4, end  -6.5 mm')
        for r in ex.map(replay, jobs): print(r)
