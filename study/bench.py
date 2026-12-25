"""Simulator side of the boundary: layouts, faults, sensors, action execution, independent scoring.

Uses the untouched study copy in ../catalog/source for the arm model, motion code and scorer.
One layout per process (the original modules keep camera calibration in globals).
"""
import contextlib
import copy
import ctypes as ct
import inspect
import json
import sys
from collections import deque
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent/'catalog'/'source'
sys.path.insert(0, str(SOURCE))
import mujoco as mj                                    # noqa: E402
import camera as cpu                                   # noqa: E402
import catalog_arm                                     # noqa: E402
import fixture as F                                    # noqa: E402
import experiment as ex                                # noqa: E402
import hard_failures as hf                             # noqa: E402
from false_done import HOME, HOVER, RELEASE_Z, TRAYS   # noqa: E402
from pick_place import GRASP_POINT, JOINTS, OPEN       # noqa: E402
from score_release import score                        # noqa: E402
sys.path.insert(0, str(HERE))
import policies as P                                   # noqa: E402
from evidence import Calibration, Frame, Packet, Reader   # noqa: E402

COUNTS = 2*np.pi/4096                                  # STS3215 encoder resolution
HISTORY = 80                                           # steps of image history kept, 0.4 s


# ---- layouts -------------------------------------------------------------------------------------
def _look(eye, right, up):
    """Camera rows as the rasteriser wants them: right, up, forward, position."""
    x = np.asarray(right, float); x /= np.linalg.norm(x)
    y = np.asarray(up, float); y = y-(y@x)*x; y /= np.linalg.norm(y)
    return np.r_[x, y, np.cross(y, x), eye]


def side_pose(elev, dist, yaw, at):
    e, a = np.deg2rad([elev, yaw])
    out = np.array([np.cos(e)*np.cos(a), np.cos(e)*np.sin(a), np.sin(e)])
    return _look(np.asarray(at)+dist*out, [-np.sin(a), np.cos(a), 0],
                 [-np.sin(e)*np.cos(a), -np.sin(e)*np.sin(a), np.cos(e)])


LAYOUTS = {
    # The frozen study's station B: trays and both cameras shifted together.
    'B': dict(red=(.204, -.095), green=(.204, .135), side=None, desk=None),
    # New: trays moved independently of each other, both cameras re-posed, separately calibrated.
    'C': dict(red=(.232, -.118), green=(.196, .108),
              side=(side_pose(13., .56, -5., (.215, -.004, .03)), 43.),
              desk=(_look([.60, -.66, .53], [.835, .550, 0], [-.300, .360, .883]), 35.)),
}


class Cameras(cpu.Cameras):
    """Original rasteriser, with an explicit pose per view and a prebuilt library."""

    def __init__(self, model, layout):
        original = cpu.compile_renderer
        cpu.compile_renderer = load_renderer
        try:
            super().__init__(model)
        finally:
            cpu.compile_renderer = original
        d = mj.MjData(model); mj.mj_forward(model, d)
        c = d.camera('desk_view'); m = c.xmat.reshape(3, 3).T.copy(); m[-1] *= -1
        lay = LAYOUTS[layout]
        self.pose = {'desk': lay['desk'] or (np.r_[m.ravel(), c.xpos], float(model.cam_fovy[c.id])),
                     'side': lay['side'] or cpu.sidecam(9)}

    def shot(self, d, view, offset=(0., 0., 0.)):
        pose, fov = self.pose[view]
        pose = np.asarray(pose, np.float32).copy(); pose[9:12] += np.asarray(offset, np.float32)
        h, w = 480, 720
        im = np.empty((h, w, 3), np.uint8)
        im[:] = np.linspace([22, 35, 49], [50, 72, 92], h)[:, None, :]
        depth = np.zeros((h, w), np.float32)
        for idx, v, f in self.objs:
            mat = self.m.geom_matid[idx]
            color = cpu.arr(self.m.geom_rgba[idx] if mat < 0 else self.m.mat_rgba[mat])
            world = cpu.arr(np.r_[d.geom_xmat[idx], d.geom_xpos[idx]])
            self.lib.draw(im.ctypes.data, depth.ctypes.data, w, h, .5*h/np.tan(np.deg2rad(fov*.5)),
                          pose.ctypes.data, world.ctypes.data, color.ctypes.data, len(v), v.ctypes.data,
                          len(f), f.ctypes.data)
        return im


def load_renderer():
    lib = ct.CDLL(str(SOURCE/'raster.so'))
    p, i = ct.c_void_p, ct.c_int
    lib.draw.argtypes = [p, p, i, i, ct.c_float, p, p, p, i, p, i, p]
    lib.draw.restype = None
    return lib


class Station:
    def __init__(self, layout):
        ex.validate(); catalog_arm.verify()
        self.layout, lay = layout, LAYOUTS[layout]
        self.model = m = catalog_arm.model('pads')
        self.nominal = {'red_tray': np.array(lay['red']), 'green_tray': np.array(lay['green'])}
        self.tray_id = {t: m.body(TRAYS[t]).id for t in self.nominal}
        self.set_trays((0., 0.))
        self.cam = Cameras(m, layout)
        kin = mj.MjData(m); addr = [m.joint(n).qposadr[0] for n in JOINTS]; g = m.body('gripper').id

        def tool(joints):
            """Forward kinematics from encoder angles only."""
            kin.qpos[addr] = joints
            mj.mj_kinematics(m, kin)
            return (kin.xpos[g]+kin.xmat[g].reshape(3, 3)@GRASP_POINT).copy()
        self.tool = tool
        self.scratch = mj.MjData(m)

    def set_trays(self, shift):
        for t, i in self.tray_id.items():
            self.model.body_pos[i, :2] = self.nominal[t]+shift

    def calibration(self):
        return load_calibration(self.layout)


def load_calibration(name):
    z = json.loads((HERE/f'calibration_{name}.json').read_text())
    z.pop('px_per_mm')
    patches = {k: np.array(v, np.uint8) for k, v in z.pop('patches').items()}
    pair = lambda d: {k: tuple(v) if isinstance(v, list) else v for k, v in d.items()}
    return Calibration(**{k: pair(v) if isinstance(v, dict) else v for k, v in z.items()}, patches=patches)


class Arm(hf.HardEnv):
    """The scripted placer, driving to where the tray is supposed to be rather than where it is."""
    nominal = None

    def move(self, target=None):
        goal, jaw = self.nominal[target], self.prev[-1]
        self._go([*goal, HOVER], jaw, 1.2)
        self._go([*goal, hf.LOW_Z if self.fault == 'held_low' else RELEASE_Z], jaw, .75)
        return 'OK'


# ---- one starting state --------------------------------------------------------------------------
class Trial:
    def __init__(self, station, case):
        self.s, self.case = station, case
        m = station.model
        station.set_trays(np.array(case.get('tray_mm', (0, 0)))/1000)
        m.eq_solref[0, 0] = case['tau']
        hf.LOW_Z = case['z']/1000
        cls = type('PlacedArm', (Arm,), dict(nominal=station.nominal))
        env = ex.setup(m, case, cls)
        env.__class__ = cls
        ex.perform(env)
        self.before = score(env)
        bonded = case['family'] in ('adhesion', 'frozen')
        self.injected = bonded and self.before['success']
        self.excluded = bonded and not self.before['success']
        if self.injected:
            F.attach(env, case['gap']/1000)
        self.env = env
        self.initial = score(env)
        self.t0 = float(env.data.time)
        self.t_release = self.t0-HISTORY*station.model.opt.timestep-.001
        self.cal = station.calibration()
        self.cache = {}         # history of requests -> packet. Physics is deterministic, pixels are the slow part.

    # ---- sensors ----
    def _pixels(self, data, view, rng, seq):
        c, sn = self.case, self.case['sensor']
        if sn == 'legacy':
            img = self.s.cam.shot(data, view)
            if c['noisy']:
                dx, dy = rng.integers(-8, 9, 2)
                a = np.pad(img, ((8, 8), (8, 8), (0, 0)), mode='edge')[8+dy:488+dy, 8+dx:728+dx]
                img = np.clip(a*rng.uniform(.86, 1.07)+rng.normal(0, 1.5, a.shape), 0, 255).astype('uint8')
            return img
        img = self.s.cam.shot(data, view, np.array(sn['cam_mm'][view])/1000).copy()
        u = rng.uniform(size=4)
        if sn['occlude'] == view or u[0] < sn['p_blip']:
            cx, cy = self.cal.desk[c['target']] if view == 'desk' else (self.cal.side[c['target']], self.cal.top[c['target']]+10)
            w, h = sn['occ_px']
            x = int(cx+sn['occ_at'][0]-w/2); y = int(cy+sn['occ_at'][1]-h/2)
            img[max(0, y):y+h, max(0, x):x+w] = (96, 99, 104)
        k = int(sn['shift_px'])
        dx, dy = rng.integers(-k, k+1, 2)
        a = np.pad(img, ((k, k), (k, k), (0, 0)), mode='edge')[k+dy:480+k+dy, k+dx:720+k+dx]
        noise = np.random.Generator(np.random.SFC64(rng.integers(2**63))).standard_normal(a.shape, np.float32)
        return np.clip(a*(sn['gain']*(1+.08*(u[1]-.5)))+sn['sigma']*noise, 0, 255).astype(np.uint8)

    def packet(self, env, history, seq, frozen):
        c, sn = self.case, self.case['sensor']
        mj.mj_forward(env.model, env.data)
        now = float(env.data.time)
        if sn == 'legacy':
            rng = np.random.default_rng([c['seed'], seq])
            frames = {v: Frame(self._pixels(env.data, v, rng, seq), now, seq) for v in ('desk', 'side')}
            jaw = OPEN if c['family'] == 'jaw' else float(env.data.joint('gripper').qpos[0])
            if c['noisy']:
                jaw += float(rng.normal(0, .009))
            return Packet(frames['desk'], frames['side'], jaw,
                          tuple(float(env.data.joint(n).qpos[0]) for n in JOINTS), now, now)
        frames = {}
        for k, v in enumerate(('desk', 'side')):
            rng = np.random.default_rng([c['seed'], 7, seq, k])
            late = rng.uniform() < sn['p_late']
            lag = (rng.uniform(.09, .32) if late else sn['delay_ms']/1000)
            n = min(int(round(lag/env.model.opt.timestep)), len(history)-1)
            if v == 'side' and frozen.get('image') is not None:
                frames[v] = Frame(frozen['image'], now-n*env.model.opt.timestep, seq); continue
            q, t = history[-1-n]
            d = self.s.scratch
            d.qpos[:] = q; mj.mj_kinematics(env.model, d); mj.mj_camlight(env.model, d)
            frames[v] = Frame(self._pixels(d, v, rng, seq), t, seq)
            if v == 'side' and c['family'] == 'frozen' and seq >= 2:
                frozen['image'] = frames[v].image      # feed sticks, but its clock keeps running
        rng = np.random.default_rng([c['seed'], 8, seq])
        enc = lambda x, s: float(np.round((x+rng.normal(0, s))/COUNTS)*COUNTS)
        true_jaw = float(env.data.joint('gripper').qpos[0])
        jaw = enc(OPEN if c['family'] == 'jaw' else true_jaw, sn['jaw_sigma'])
        return Packet(frames['desk'], frames['side'], jaw,
                      tuple(enc(float(env.data.joint(n).qpos[0]), sn['enc_sigma']) for n in JOINTS), now, now)

    # ---- run one policy from a private copy of the same state ----
    def run(self, name, policy, trace=None, cache=True):
        c, m = self.case, self.s.model
        e = F.clone(self.env)
        # The arm has been at rest for longer than this window, so earlier frames would look the same.
        dt, q0, t0 = m.opt.timestep, e.data.qpos.copy(), float(e.data.time)
        history = deque([(q0, t0-k*dt) for k in range(HISTORY-1, -1, -1)], maxlen=HISTORY)
        original, frozen, peak = mj.mj_step, {}, [0.]
        if trace is not None:
            trace.append(e.data.qpos.copy())

        def step(model, d):
            original(model, d)
            if d is not e.data:
                return
            if d.eq_active[0]:
                g = d.body('gripper')
                err = 1000*np.linalg.norm(d.body('block').xpos-g.xpos-g.xmat.reshape(3, 3)@model.eq_data[0, 3:6])
                peak[0] = max(peak[0], float(err))
                if c['break_mm'] and err > c['break_mm']:
                    d.eq_active[0] = 0
            history.append((d.qpos.copy(), float(d.time)))
            if trace is not None:
                trace.append(d.qpos.copy())
        reader = Reader(self.cal, self.s.tool, c['target'], self.t_release)
        readings, actions, seq, past = [], [], 0, []
        origin = e._tool_point().copy()

        def observe():
            nonlocal seq
            seq += 1
            past.append('observe')
            key = tuple(past)
            if cache and key in self.cache:
                packet, stuck = self.cache[key]
                frozen.update(stuck)
            else:
                packet = self.packet(e, history, seq, frozen)
                self.cache[key] = packet, dict(frozen)
            r = reader.read(packet)
            readings.append(r)
            return r

        def execute(a):
            stuck = c['persistent']
            jaw = e.prev[-1]
            if type(a) is P.Open:
                if not stuck:
                    e.data.eq_active[0] = 0
                e._go(e._tool_point(), jaw if stuck else OPEN, .65)
                if a.settle:
                    e.settle(a.settle)
            elif type(a) is P.Lift:
                e._go(origin+[0, 0, a.mm/1000], jaw, a.seconds); e.settle(a.settle)
            elif type(a) is P.Lower:
                e._go(origin, jaw, a.seconds); e.settle(a.settle)
            elif type(a) is P.Wait:
                e.settle(a.seconds)
            elif type(a) is P.Retreat:
                e._go([*e.xy, HOVER], jaw, .75); e._go(HOME, jaw, 1.); e.settle(1.5)
            else:
                raise TypeError(f'{name} asked for an unsupported action: {a!r}')
        mj.mj_step = step
        refused = None
        try:
            first = observe()
            start = float(e.data.time)
            gen = policy(first, self.cal, tuple(self.s.nominal[c['target']]))
            assert inspect.isgenerator(gen)
            reply = None
            try:
                while True:
                    a = gen.send(reply)
                    if type(a) is P.Observe:
                        reply = observe()
                    else:
                        actions.append(type(a).__name__); past.append(a); reply = None
                        try:
                            execute(a)
                        except RuntimeError as exc:         # unreachable pose: stop where we are
                            refused = str(exc); verdict = 'review'
                            break
            except StopIteration as stop:
                verdict = stop.value
        finally:
            mj.mj_step = original
        if verdict not in ('done', 'miss', 'review'):
            raise ValueError(f'bad verdict {verdict!r}')
        end = score(e)
        bond = bool(e.data.eq_active[0])
        ok = end['success'] and not bond
        return dict(verdict=verdict, seconds=round(float(e.data.time)-start, 4), actions=actions, refused=refused,
                    readings=[_public(r) for r in readings], physics=end, bond=bond,
                    supported=end['min_floor_N'] > .001, verified=ok and verdict == 'done',
                    wrong=not ok and verdict == 'done', released=ok, peak_stretch_mm=round(peak[0], 3)), readings


def _public(r):
    f = lambda x: None if x is None else round(float(x), 6)
    return dict(t=round(r.t, 4), camera=r.camera, decision=r.decision, reason=r.reason, jaw=f(r.jaw),
                z=f(r.xyz[2]) if r.xyz else None, top=f(r.top), gap=f(r.gap), contained=r.contained, valid=r.valid)
