"""How often does the block slip when command timing jitters and the block starts a hair off? Small lift, down, then the 52 mm lift with the jaw shut."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(H), str(H/'tests'), str(H.parent/'study')]
GRIPS = {'current: z 27, jaw -.12': (.027, -.12, 1), 'z 27, jaw +.06': (.027, .06, 1), 'z 27, jaw +.08': (.027, .08, 1), 'z 24, jaw -.12': (.024, -.12, 1), 'z 24, jaw +.06': (.024, .06, 1), 'z 27, jaw -.12, half speed': (.027, -.12, 2)}
STEPS, N, _made = (.002, .005), 14, {}


def setup(z):
    if z not in _made:
        import bench as B, exported, mujoco as mj
        from pick_place import solve_pose
        ref = B.Station('B'); x, y = ref.nominal['red_tray']; k = mj.MjData(ref.model); seed = np.array([0, -.8, .45, 1.3, 0.])
        _made[z] = exported.station(), dict(high=np.array(json.loads((H/'motion.json').read_text())['poses']['high']), **{n: solve_pose(ref.model, k, np.array([x-.006, y, h]), seed) for n, h in dict(hover=.074, grasp=z, small=z+.03, test=z+.052).items()})
    return _made[z]


def one(a):
    import kin, mujoco as mj
    grip, step, i = a; z, jaw, slow = GRIPS[grip]; s, P = setup(z); m = s.model; m.opt.timestep = step; d = mj.MjData(m); rng = np.random.default_rng([i, 7])
    u = [m.actuator(n).id for n in kin.NAMES]; q = [m.joint(n).qposadr[0] for n in kin.NAMES]; tool = kin.arm().tool
    d.joint('block_free').qpos[:2] += rng.uniform(-2e-4, 2e-4, 2) if any(m.joint(j).name == 'block_free' for j in range(m.njnt)) else 0
    plan = [('high', .55, 1.5), ('hover', .55, 1.2), ('grasp', .55, 1.), ('grasp', jaw, 1.), ('grasp', jaw, .6), ('small', jaw, 1.2*slow), ('small', jaw, 2.), ('grasp', jaw, 1.2*slow), ('grasp', jaw, 1.), ('test', jaw, 1.5*slow), ('test', jaw, 2.)]
    here, out = d.qpos[q].copy(), {}
    for k, (n, j, sec) in enumerate(plan):
        goal, c = np.array([*P[n], j]), round(sec*20); t0 = d.time
        for w in np.arange(1, c+1)/c:
            late = t0+w*sec+rng.uniform(0, .04)        # one command every 50 ms, arriving up to 40 ms late
            while d.time < late: mj.mj_step(m, d)
            d.ctrl[u] = here+(goal-here)*w*w*(3-2*w)
        here = goal; out[k] = 1000*(d.body('block').xpos[2]-tool(d.qpos[q[:5]])[2])
    return grip, step, out[6]-out[4], out[10]-out[8], 1000*d.body('block').xpos[2]-20.9


if __name__ == '__main__':
    jobs = [(g, s, i) for g in GRIPS for s in STEPS for i in range(N)]
    with ProcessPoolExecutor(6) as ex: R = list(ex.map(one, jobs, chunksize=N))
    for g in GRIPS:
        for s in STEPS:
            r = np.array([x[2:] for x in R if x[:2] == (g, s)])
            print(f'{g:28} {1000*s:.0f} ms  slips over 1 mm: small {sum(abs(r[:,0]) > 1):2}/{N}  test {sum(abs(r[:,1]) > 1):2}/{N}  worst {r[:,:2].min():+5.1f} mm  lowest final rise {r[:,2].min():5.1f} mm')
