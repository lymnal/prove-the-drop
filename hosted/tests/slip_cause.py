"""Hosted trial 2 against local replays: motor effort while holding (is the block heavier?), jaw angle and slip under weaker solvers."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(H), str(H/'tests'), str(H.parent/'study')]
rows = lambda n: [json.loads(l) for l in (H/'evidence_v2'/'trial'/f'{n}.jsonl').read_text().splitlines()]
CASES = [dict(), *[dict(noslip_iterations=n) for n in (1, 2, 3, 5)], *[dict(mass=k) for k in (3, 7, 36)], *[dict(friction=f) for f in (.2, .3, .4, .5)], dict(solver=0), dict(solver=1), dict(iterations=3), dict(iterations=1),
         dict(noslip_iterations=3, mass=7), dict(friction=.4, mass=7), dict(noslip_iterations=3, friction=.5), dict(multiccd=1), dict(multiccd=1, noslip_iterations=3), dict(boxes=1), dict(boxes=1, friction=.5)]
SLOTS = (16.0, 31.5)                                  # holding the block at the small lift; empty at the test height


def replay(case):
    import exported, kin, mujoco as mj
    s = exported.station(); m = s.model; d = mj.MjData(m); p = dict(case); m.opt.timestep = .005
    m.geom_friction[:, 0] *= p.pop('friction', 1.); k = p.pop('mass', 1); b = m.body('block').id; m.body_mass[b] *= k; m.body_inertia[b] *= k
    if p.pop('multiccd', 0): m.opt.enableflags |= int(mj.mjtEnableBit.mjENBL_MULTICCD)
    if p.pop('boxes', 0):                              # drop the finger meshes, keep the pads
        for g in range(m.ngeom):
            if m.geom_type[g] == 7: m.geom_contype[g] = m.geom_conaffinity[g] = 0
    for a, v in p.items(): setattr(m.opt, a, v)
    mj.mj_setConst(m, d); mj.mj_resetData(m, d)
    C = rows('commands'); t0 = C[0]['tx']; u = [m.actuator(n).id for n in kin.NAMES]; q = [m.joint(n).qposadr[0] for n in kin.NAMES]; tool = kin.arm().tool
    i, out, jaw, rel = 0, {}, [], []
    while d.time < 32:
        while i < len(C) and C[i]['tx']-t0+.1 <= d.time:
            d.ctrl[u] = [C[i]['sent'][n] for n in kin.NAMES]; i += 1
        mj.mj_step(m, d)
        if 10.8 < d.time < 17.4: jaw.append(d.qpos[q[5]]); rel.append(1000*(d.body('block').xpos[2]-tool(d.qpos[q[:5]])[2]))
        for t in SLOTS:
            if t not in out and d.time >= t: out[t] = d.actuator_force[u][1:4].round(3).tolist()
    return case, out, min(jaw), max(jaw), rel[-1]-rel[0]


if __name__ == '__main__':
    J = rows('joints'); t0 = rows('commands')[0]['tx']
    at = lambda t: np.median([[j['message']['efforts'][f'_{k}'] for k in (2, 3, 4)] for j in J if abs(j['rx']-t0-t) < .5], axis=0).round(3).tolist()
    w = [j['message']['positions']['_6'] for j in J if 10.8 < j['rx']-t0 < 17.4]
    print(f'hosted trial 2{"":36} effort holding {at(SLOTS[0])} empty {at(SLOTS[1])}  jaw {min(w):.3f} to {max(w):.3f}  slip  -6.5 mm')
    with ProcessPoolExecutor(6) as ex:
        for c, o, a, b, r in ex.map(replay, CASES):
            print(f'{str(c or "as exported, 5 ms"):50} effort holding {o[SLOTS[0]]} empty {o[SLOTS[1]]}  jaw {a:.3f} to {b:.3f}  slip {r:+5.1f} mm')
