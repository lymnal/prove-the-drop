"""The only file that talks to Cyberwave. Simulation only, and it refuses anything it cannot confirm.

Never uses joints.get() or joints.on_update(): in cyberwave 0.7.6 both can hand back our own commands.
Joint and block readings come from raw messages marked "sim" by the simulator.
"""
import json
import math
import re
import threading
from kin import NAMES

SIMULATOR, HARDWARE = 'sim', {'edge', 'edge_leader', 'edge_follower', 'tele'}
JOINT_NAMES = (NAMES, tuple('123456'), tuple(f'_{i}' for i in range(1, 7)))
RESERVED = {'source_type', 'timestamp', 'type', 'ts', 'session_id'}


class Abort(RuntimeError):
    """Stop the run now."""


def plain(exc):
    """Error text for files and the screen. SDK errors end with request headers, which hold the start of the key."""
    text = re.split(r'HTTP response headers|Request headers|Authorization header', str(exc))[0]
    return re.sub(r'cw_\w+', 'cw_[hidden]', text).strip()


def joint_values(message):
    """All three documented payload shapes -> {name: radians}."""
    if isinstance(message.get('positions'), dict):
        raw = message['positions']
    elif 'joint_name' in message:
        raw = {message['joint_name']: (message.get('joint_state') or {}).get('position')}
    else:
        raw = {k: v for k, v in message.items() if k not in RESERVED}
    return {str(k): float(v) for k, v in raw.items() if type(v) in (int, float) and math.isfinite(v)}


class Link:
    def __init__(self, cw, target, clock, on_joint=None, on_block=None, on_command=None):
        self.cw, self.target, self.clock = cw, target, clock
        self.on_joint, self.on_block, self.on_command = on_joint or _none, on_block or _none, on_command or _none
        self.lock, self.joints, self.block, self.alarm = threading.Lock(), {}, None, None
        self.sim = self.arm = None
        self.begun = False
        self.rejected = 0

    # ---- barriers ----
    def gate(self):
        c = self.cw.config
        if c.runtime_mode != 'simulation' or c.source_type not in ('sim', 'sim_tele'):
            raise Abort(f'not in simulation mode (mode {c.runtime_mode}, source {c.source_type})')
        if self.alarm:
            raise Abort(self.alarm)

    def connect(self):
        self.gate()
        env, t = self.target['environment_id'], self.target
        found = {}
        for key in ('arm', 'block', 'desk', 'side'):
            twin = self.cw.twin(twin_id=t[key], environment_id=env)
            if str(twin.uuid) != t[key] or str(twin.environment_id) != env:
                raise Abort(f'{key} is not the item written in target.json')
            found[key] = twin
        self.arm, self.block_twin, self.cameras = found['arm'], found['block'], {v: found[v] for v in ('desk', 'side')}
        blind = [v for v, c in self.cameras.items() if not hasattr(c, 'get_frame')]
        if blind:
            raise Abort(f'the {" and ".join(blind)} item cannot return pictures')
        data = self.arm._data                          # the scene export says "no controller", so ask the robot itself before anything is billed
        if not (data.get('controller_policy_uuid') if isinstance(data, dict) else getattr(data, 'controller_policy_uuid', None)):
            raise Abort('the robot has no controller attached, so it could ignore every command. Choose one in its Controller section')
        listed = [str(n) for n in self.arm.joints.list()]
        match = [names for names in JOINT_NAMES if set(names) == set(listed)]
        if len(match) != 1:
            raise Abort(f'unknown joint names {sorted(listed)}')
        self.wire = dict(zip(NAMES, match[0])); self.local = {w: n for n, w in self.wire.items()}
        if self.cw.environments.simulations.get_active(env) is not None:
            raise Abort('a simulation is already running in this environment')

    def start(self, seconds):
        self.gate()
        sims, env = self.cw.environments.simulations, self.target['environment_id']
        self.begun = True                              # connect() saw none running, so from here any active one is ours
        self.sim = sims.start(env, backend='mujoco', duration=float(seconds))
        self.sim.wait_until_active(timeout=120)
        if (self.sim.backend or 'mujoco') != 'mujoco':
            raise Abort(f'unexpected simulator {self.sim.backend}')
        mqtt, prefix = self.cw.mqtt, self.cw.config.topic_prefix or ''
        if not mqtt.connected:
            mqtt.connect()
        mqtt.subscribe(f'{prefix}cyberwave/joint/{self.arm.uuid}/update', self._joint, no_local=True, subscriber_key='proof-joint')
        mqtt.subscribe(f'{prefix}cyberwave/twin/{self.block_twin.uuid}/position', self._position, no_local=True, subscriber_key='proof-block')
        return self.sim.simulation_id

    def still_running(self):
        self.sim.refresh()
        if self.sim.status != 'running':
            raise Abort(f'the simulation is {self.sim.status}')

    def stop(self):
        """Stop and confirm. Raises if the simulation may still be running and costing credits."""
        if not self.begun:
            return
        env, sims, error = self.target['environment_id'], self.cw.environments.simulations, None
        for _ in range(10):
            try:
                active = sims.list(env)
                if not active:
                    return
                for s in active:
                    sims.stop(env, s.simulation_id)
            except Exception as exc:                   # keep trying: this is the call that ends the cost
                error = exc
            self.clock.sleep(2)
        raise Abort(f'COULD NOT CONFIRM that the simulation stopped. Stop it in the browser now. {plain(error) if error else ""}')

    # ---- readings ----
    def _joint(self, message):
        if not isinstance(message, dict):
            return
        source, now = str(message.get('source_type')), self.clock.now()
        if source in HARDWARE:
            self.alarm = f'a "{source}" joint message arrived: a real robot or live control may be connected'
        if source != SIMULATOR:
            self.rejected += 1
            return
        self.on_joint(dict(rx=now, message=message))
        with self.lock:
            for k, v in joint_values(message).items():
                if k in self.local:
                    self.joints[self.local[k]] = (v, now)

    def _position(self, message):
        p = message.get('position') if isinstance(message, dict) else None
        if not isinstance(p, dict) or message.get('source_type') != SIMULATOR:
            return
        xyz = [p.get(k) for k in 'xyz']
        if not all(type(v) in (int, float) and math.isfinite(v) for v in xyz):
            return
        self.block = (tuple(map(float, xyz)), self.clock.now())
        self.on_block(dict(rx=self.block[1], message=message))

    def measured(self, after):
        """Newest simulator reading of all six joints, or None if any is older than `after`."""
        with self.lock:
            if len(self.joints) < 6 or min(t for _, t in self.joints.values()) <= after:
                return None
            return {n: self.joints[n][0] for n in NAMES}, min(t for _, t in self.joints.values())

    # ---- actions ----
    def send(self, pose):
        self.gate()
        if set(pose) != set(NAMES) or not all(math.isfinite(v) for v in pose.values()):
            raise Abort('refused a malformed command')
        self.on_command(dict(tx=self.clock.now(), sent=pose))
        self.arm.joints.set({self.wire[n]: float(v) for n, v in pose.items()}, degrees=False)

    def picture(self, view):
        self.gate()
        data = self.cameras[view].get_frame(format='bytes')
        if not data:
            raise Abort(f'no picture from the {view} camera')
        return bytes(data)


def _none(_):
    pass


def dumps(x):
    return json.dumps(x, allow_nan=False, separators=(',', ':'))
