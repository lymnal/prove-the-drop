"""A local stand-in for the parts of cyberwave 0.7.6 that link.py uses, backed by MuJoCo and the public arm model.

Copies the behaviour read from the SDK source and seen in the first hosted trial: plain positions place the joints with no speed,
targets are followed by the motors (assumed), ended runs stay listed, pictures are 640 x 426. Commands go out marked sim_tele, simulator reports come back marked sim,
joints.get() is a trap, pictures are "latest frame" with no time. `fault` switches on one failure at a time.
"""
import io
import sys
from collections import deque
from pathlib import Path
from types import SimpleNamespace as NS
import numpy as np
from PIL import Image
HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [p for p in (str(HERE), str(HERE.parent/'study')) if p not in sys.path]
import bench as B                                      # noqa: E402
from bench import mj                                   # noqa: E402
import kin                                             # noqa: E402

IDS = dict(environment_id='env-1', arm='arm-1', block='block-1', desk='desk-1', side='side-1')
WIRE = [f'_{i}' for i in range(1, 7)]
_station = []


def station():
    if not _station:
        s = B.Station('B'); s.model.geom('block_geom').rgba[:] = kin.scene()['block']['rgba']; _station.append(s)
    return _station[0]


class World:
    """Physics, one shared clock, delayed messages and delayed pictures."""
    LAG, FRAME_LAG, CALL = .12, .5, .04                # seconds: message delay, picture delay, cost of one call

    def __init__(self, fault=None, s=None):
        self.fault, self.s, self.ran = fault, s or station(), 0.
        self.lag = 4. if fault == 'slow_pictures' else self.FRAME_LAG; m = self.m = self.s.model
        self.d, self.view = mj.MjData(m), mj.MjData(m)
        self.ctrl = [m.actuator(n).id for n in kin.NAMES]; self.q = [m.joint(n).qposadr[0] for n in kin.NAMES]
        self.d.joint('block_free').qpos[:] = [*kin.scene()['block']['position_m'], 1, 0, 0, 0]
        mj.mj_forward(m, self.d)
        self.t0, self.running, self.started = 1_000_000_000., False, None
        self.wall, self.k, self.sims, self.subs, self.queue = 0., 0, [], {}, deque()
        self.history = deque([(0., self.d.qpos.copy())], maxlen=1600)
        self.sent = 0; self.frozen = {}; self.v = [m.joint(n).dofadr[0] for n in kin.NAMES]

    def now(self):
        return self.t0+self.wall

    def sleep(self, s):
        end = self.wall+s
        while self.wall < end-1e-9:
            self.wall += .005; self.k += 1
            if self.running:
                self.ran += .005
                while self.d.time < self.ran-1e-9:      # exported scenes step at 2 ms
                    mj.mj_step(self.m, self.d)
                    if self.fault == 'slips':
                        self.slip()
                self.history.append((self.wall, self.d.qpos.copy()))
                if self.k % 10 == 0:
                    self.report()
                if self.fault == 'dies' and self.sent > 60:
                    self.running, self.sims[-1].status = False, 'failed'
            while self.queue and self.queue[0][0] <= self.wall:
                _, topic, msg = self.queue.popleft()
                for f in self.subs.get(topic, {}).values():
                    f(msg)

    def slip(self):
        """Seen in hosted trial 2: partway up, the block drops 6.5 mm and slides 3 mm in the jaw, then holds."""
        at = self.d.joint('block_free').qpos; self.fresh = getattr(self, 'fresh', True) or at[2] < .025
        if self.fresh and at[2] > .0375:
            at[2] -= .0065; at[1] += .003; self.fresh = False; self.slips = getattr(self, 'slips', 0)+1

    def post(self, topic, msg):
        self.queue.append((self.wall+self.LAG, topic, msg))

    def report(self):
        joints = 'cyberwave/joint/arm-1/update'
        turned = self.fault in ('turns_to_echo', 'turns_to_echo_as_sim') and self.sent > 20
        if not turned and self.fault not in ('no_joints', 'echo_only', 'echo_as_sim'):
            q = {w: float(self.d.qpos[a]) for w, a in zip(WIRE, self.q)}
            if self.fault == 'one_joint_missing':
                q.pop('_3')
            if not (self.fault == 'joints_stop' and self.sent > 212):
                v = {} if self.fault == 'no_speeds' else dict(velocities={w: float(self.d.qvel[a]) for w, a in zip(WIRE, self.v)})
                self.post(joints, dict(source_type='sim', positions=q, timestamp=self.now(), **v))
        if self.fault == 'hardware' and self.sent > 30:
            self.post(joints, dict(source_type='edge_follower', positions={'_1': 0.}, timestamp=self.now()))
        if self.fault != 'no_block':
            x, y, z = map(float, self.d.body('block').xpos)
            self.post('cyberwave/twin/block-1/position', dict(source_type='sim', position=dict(x=x, y=y, z=z), timestamp=self.now()))

    def command(self, values, targets=True):
        self.sent += 1
        if self.fault == 'send_fails' and self.sent > 40:
            raise TimeoutError('publish timed out')
        if self.fault == 'ctrl_c' and self.sent > 40:
            raise KeyboardInterrupt
        if self.fault != 'arm_ignores':
            for w, v in values.items():
                i = WIRE.index(w); self.d.ctrl[self.ctrl[i]] = v
                if not targets or self.fault == 'places_joints':
                    self.d.qpos[self.q[i]] = v; self.d.qvel[self.v[i]] = 0
        if self.fault != 'no_joints':                  # the platform may rebroadcast commands, so every run has these
            fake = self.fault in ('echo_as_sim', 'turns_to_echo_as_sim')
            self.post('cyberwave/joint/arm-1/update', dict(source_type='sim' if fake else 'sim_tele', **{'positions' if fake or not targets else 'target_positions': dict(values)}, timestamp=self.now()))
        self.sleep(.002)

    def jpeg(self, view):
        self.sleep(self.CALL)
        late = self.sent > 212
        if self.fault == 'no_pictures' or (self.fault == 'pictures_stop' and late):
            return None
        if self.fault == 'stuck_'+view and late and view in self.frozen:
            return self.frozen[view]
        q = next((q for t, q in reversed(self.history) if t <= self.wall-self.lag), self.history[0][1])
        self.view.qpos[:] = q; mj.mj_kinematics(self.m, self.view); mj.mj_camlight(self.m, self.view)
        im, f = Image.fromarray(self.s.cam.shot(self.view, view)), io.BytesIO()
        im.resize((640, 480) if self.fault == 'picture_size' else (640, 426), Image.Resampling.BICUBIC).save(f, 'JPEG', quality=90)
        self.frozen[view] = f.getvalue()
        return f.getvalue()


class Sim:
    def __init__(self, w, env, backend, duration):
        self.w, self.environment_id, self.backend, self.duration = w, env, backend, duration
        self.simulation_id, self.status = f'sim-{len(w.sims)+1}', 'loading'

    def wait_until_active(self, timeout=120., poll=2.):
        if self.w.fault == 'never_starts':
            raise RuntimeError(f'Simulation {self.simulation_id} not active after {timeout:.0f}s')
        self.w.sleep(3); self.status, self.w.running = 'running', True
        return self

    def refresh(self):
        self.w.sleep(self.w.CALL); return self


class Cyberwave:
    def __init__(self, world, mode='simulation', environment_id=None):
        self.w, w = world, world
        source = 'sim' if mode == 'simulation' else 'edge'

        def targets(uuid, values, source_type=None, as_targets=False):
            assert uuid == 'arm-1' and source_type == 'sim_tele' and set(values) == set(WIRE)
            if w.fault == 'turns_live' and w.sent > 40:
                self.config.runtime_mode = 'live'
            w.command(values, as_targets); return w.fault != 'not_sent'
        self.config = NS(runtime_mode=mode, source_type=source, topic_prefix='')
        self.mqtt = NS(connected=False, connect=lambda: setattr(self.mqtt, 'connected', True),
                       update_joints_state=targets, subscribe=lambda topic, f, qos=0, no_local=False, subscriber_key=None: w.subs.setdefault(topic, {}).__setitem__(subscriber_key, f))

        def start(env, *, backend='mujoco', stream_data=True, duration=None):
            w.sims.append(Sim(w, env, backend, duration))
            if w.fault == 'start_times_out':
                raise TimeoutError('no answer')
            return w.sims[-1]

        def stop(env, sid):
            w.sleep(w.CALL)
            if w.fault == 'stop_fails':
                raise RuntimeError('503')
            for s in w.sims:
                if s.simulation_id == sid:
                    s.status, w.running = 'stopped', False
        active = lambda env: [s for s in w.sims if s.status in ('loading', 'running')]
        self.environments = NS(simulations=NS(start=start, stop=stop, list=lambda env: list(w.sims), get_active=lambda env: (active(env) or [None])[0]))
        if w.fault == 'already_running':
            w.sims.append(Sim(w, 'env-1', 'mujoco', 60)); w.sims[-1].status = 'running'

    def twin(self, asset_key=None, environment_id=None, twin_id=None):
        w, names = self.w, WIRE if self.w.fault != 'odd_names' else ['a', 'b', 'c', 'd', 'e', 'f']
        env = 'env-2' if w.fault == 'wrong_environment' else environment_id

        def trap(*a, **k):
            raise AssertionError('joints.get and on_update can return our own commands, and joints.set places the joints')
        return NS(uuid='other' if w.fault == 'wrong_item' and twin_id == 'arm-1' else twin_id, environment_id=env, _data=dict(controller_policy_uuid=None if w.fault == 'no_controller' else 'policy-1'),
                  joints=NS(list=lambda: list(names), set=trap, get=trap, on_update=trap),
                  get_frame=lambda format='bytes', **k: w.jpeg({'desk-1': 'desk', 'side-1': 'side'}[twin_id]))
