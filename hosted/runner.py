"""One guarded episode in a Cyberwave hosted simulation. Never a real robot.

    python runner.py trial   --use-credits        Stage 3: one trial run, no verdict
    python runner.py 1       --use-credits        Stage 4: episodes 1 to 6, in order
    python runner.py 1 --repeat --use-credits     once, only if episode 1 stopped on an error

Needs CYBERWAVE_API_KEY in this terminal, target.json, and the frozen plan.json. The key is never read or saved here.
Any doubt stops the run, and every exit path stops the simulation.
"""
import argparse
import hashlib
import io
import json
import math
import os
import platform
import sys
import time
from datetime import datetime
from pathlib import Path
import numpy as np
from PIL import Image
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check as C                                      # noqa: E402
import kin                                             # noqa: E402
from link import DRIVEN, Abort, Link, dumps, plain             # noqa: E402

SDK = '0.7.6'
LIMIT_S = {'trial': 600., 'episode': 300.}
TOTAL_S = 2400.                    # 40 minutes over every run, earlier plan versions included, about 0.4 credits
ROOT = HERE/'evidence_v2'          # evidence/ holds the failed trial of plan version 1. The trial in here ran under version 2
HOSTED_SIZE = (640, 426)           # what Cyberwave returns for a 720 x 480 camera
STEP_RAD = .065                    # largest change between two commands
ARRIVE_RAD, ARRIVE_S = .03, 6.
REPORT_S = 20.                     # wait for the first joint report
SETTLE_S, PICTURE_WAIT_S, SETTLED_S, SAME_GAP_S, REPORTS_S = .6, 2., 12., 1., 6.
GRIPPED = (.02, .25)               # the block stops the jaw here. The command is -0.12
P, E = C.P, C.E


class RealClock:
    now = staticmethod(time.time)
    sleep = staticmethod(time.sleep)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Run:
    def __init__(self, cw, target, episode, out, clock, label, calibration=None, sdk=SDK):
        self.out, self.clock, self.episode = Path(out), clock, episode
        self.motion = json.loads((HERE/'motion.json').read_text())
        self.kind = 'trial' if episode['condition'] == 'trial' else 'episode'
        self.limit = LIMIT_S[self.kind]
        self.cal = C.load_calibration(calibration) if calibration else None
        if self.cal is None and self.kind != 'trial':
            raise Abort('episodes need a calibration file')
        self.out.mkdir(parents=True)                   # refuses to touch an earlier run
        self.link = Link(cw, target, clock, *(self.saver(f) for f in ('joints', 'block', 'commands')))
        self.info = dict(label=label, episode=episode, status='started', verdict=None, stopped_by=None, simulation_id=None,
                         simulation_stopped=None, sdk=sdk, python=platform.python_version(), target=target,
                         target_note='private: contains workspace item ids', start=self.stamp(), end=None, simulation_s=None,
                         calibration=sha(calibration) if calibration else None, plan=sha(HERE/'plan.json') if (HERE/'plan.json').exists() else None)
        self.save_info()
        self.looks, self.after, self.last, self.deadline = 0, [], {}, None

    # ---- files: one open per row, so nothing depends on a handle staying valid ----
    def saver(self, name):
        def save(row):
            with (self.out/f'{name}.jsonl').open('a') as f:
                f.write(dumps(row)+'\n')
        return save

    def log(self, text, **more):
        self.saver('log')(dict(t=self.clock.now(), text=text, **more))

    def save_info(self):
        (self.out/'run.json').write_text(json.dumps(self.info, indent=1, allow_nan=False)+'\n')

    def stamp(self):
        return datetime.fromtimestamp(self.clock.now()).astimezone().isoformat(timespec='seconds')

    # ---- time ----
    def tick(self):
        if self.deadline and self.clock.now() > self.deadline:
            raise Abort(f'time limit of {self.limit:.0f} s reached')

    def pause(self, seconds):
        self.tick(); self.clock.sleep(seconds); self.tick()

    # ---- motion ----
    def goal(self, name, jaw):
        return dict(zip(kin.NAMES, (*self.motion['poses'][name], jaw)))

    def arrive(self, sent, names):
        end, seen = self.clock.now()+ARRIVE_S, None
        while self.clock.now() < end:
            m = self.link.measured(after=sent)
            if m:
                seen = m[0]
                if all(abs(seen[n]-self.pose[n]) <= ARRIVE_RAD for n in names):
                    return seen
            self.pause(.1)
        if seen is None:
            self.link.still_running()
            raise Abort('no complete joint report from the simulator after a command')
        worst = max(names, key=lambda n: abs(seen[n]-self.pose[n]))
        raise Abort(f'{worst} did not reach its target: measured {seen[worst]:.3f}, sent {self.pose[worst]:.3f}')

    def move(self, name, jaw, seconds, check_jaw=False):
        self.link.still_running()
        start, goal = dict(self.pose), self.goal(name, jaw)
        far = max(abs(goal[n]-start[n]) for n in goal)
        n = max(round(seconds*self.motion['rate_hz']), math.ceil(1.5*far/STEP_RAD), 1)
        for i in range(1, n+1):
            f = i/n; f = f*f*(3-2*f)
            self.tick()
            self.pose = {k: start[k]+f*(goal[k]-start[k]) for k in goal}
            self.link.send(self.pose); sent = self.clock.now()
            self.clock.sleep(1/self.motion['rate_hz'])
        self.pause(SETTLE_S)
        return self.arrive(sent, kin.NAMES if check_jaw else kin.NAMES[:5])

    # ---- evidence ----
    def look(self, changed=False):
        """Two pictures and one joint report. `changed`: the arm moved, so both pictures have to be new."""
        self.pause(PICTURE_WAIT_S)
        begin, k, frames, files = self.clock.now(), self.looks+1, {}, {}
        end, before = begin+SETTLED_S, None
        while True:                                    # a delayed feed can show a half-finished move: wait until it stops changing
            self.tick()
            new = {}
            for v in ('desk', 'side'):
                data = self.link.picture(v); new[v] = (data, self.clock.now(), decode(data, self.kind == 'trial'))
            steady = before and all(same(before[v][2], new[v][2]) for v in new)
            if steady and not (changed and any(same(self.last[v], new[v][2]) for v in new)):
                break
            if self.clock.now() > end:
                raise Abort('a picture did not change after the arm moved' if steady else 'the pictures never settled')
            before = new; self.pause(SAME_GAP_S)
        for v, (data, t, im) in new.items():
            files[v] = f'look_{k}_{v}.jpg'
            (self.out/files[v]).write_bytes(data)
            self.last[v], frames[v] = im, E.Frame(im, t, k)
        settled = self.clock.now()-begin
        while (m := self.link.measured(after=begin)) is None:
            if self.clock.now() > begin+settled+REPORTS_S:
                raise Abort('joint reports from the simulator stopped')
            self.pause(.1)
        joints, t_enc = m
        self.looks = k
        fault = self.episode['condition'] == 'held' and self.released
        jaw = self.motion['jaw_open'] if fault else joints['gripper']
        row = dict(look=k, after=self.after, pictures=files, t={v: f.t for v, f in frames.items()}, t_note='time received, capture time unknown',
                   joints=[joints[n] for n in kin.NAMES[:5]], jaw=jaw, jaw_measured=joints['gripper'], jaw_fault=fault, settle_s=round(settled, 2), t_enc=t_enc, now=self.clock.now())
        self.saver('looks')(row); self.after = []
        return E.Packet(frames['desk'], frames['side'], jaw, tuple(row['joints']), t_enc, row['now'])

    # ---- the episode ----
    def place(self):
        """Take hold of the block in the tray, lift it a little, put it back."""
        end = self.clock.now()+REPORT_S
        while (m := self.link.measured(after=0)) is None:
            if self.clock.now() > end:
                raise Abort('no complete joint report from the simulator')
            self.pause(.2)
        self.pose = m[0]
        jaw_open, shut = self.motion['jaw_open'], self.motion['jaw_closed']
        self.released = False
        self.move('high', jaw_open, 2.5, True); self.info['driven'] = share = self.link.driven()
        if share is None or share < DRIVEN:
            raise Abort('the simulator reports no joint speeds' if share is None else f'the simulator places the joints instead of driving the motors (speed ratio {share:.2f}), so it cannot lift the block')
        self.move('hover', jaw_open, 2.); self.move('grasp', jaw_open, 1.5)
        held = self.move('grasp', shut, 1.)['gripper']
        if abs(held-shut) < .05:
            raise Abort('the jaw reads fully closed: either it missed the block or the report repeats our command')
        if not GRIPPED[0] <= held <= GRIPPED[1]:
            raise Abort(f'the jaw stopped at {held:.3f}, which is not a grip on the block')
        self.log('gripped', jaw=held)
        self.move('small', shut, 1.2)
        if self.kind == 'trial':
            self.look(); self.after = ['small lift']
        self.move('grasp', shut, 1.2); self.pause(.5)

    def open(self):
        self.released = True
        if self.episode['condition'] == 'held':
            self.log('SCRIPTED FAULT: open command withheld, false "jaw open" reading supplied')
        else:
            self.move('grasp', self.motion['jaw_open'], 1., True)

    def act(self, a):
        jaw = self.pose['gripper']
        if type(a) is P.Open:
            self.open()
        elif type(a) is P.Lift:
            if a.mm != self.motion['test_lift_mm']:
                raise Abort(f'unexpected lift of {a.mm} mm')
            self.move('test', jaw, 1.5)
        elif type(a) is P.Lower:
            empty = jaw == self.motion['jaw_open']     # nothing to put down, and a finger could land on the block
            self.move('small' if empty else 'grasp', jaw, 1.5)
        elif type(a) is P.Wait:
            self.pause(max(a.seconds, .5))
        else:
            raise Abort(f'unsupported action {a!r}')
        self.after.append(type(a).__name__)

    def decide(self):
        self.open()
        center = self.cal.centers['red_tray']
        reader = C.Reader(self.cal, kin.arm().tool, 'red_tray', self.clock.now())
        verdict, reply = None, reader.read(self.look())
        policy = C.lift_check(reply, self.cal, center); reply = None
        try:
            while True:
                a = policy.send(reply)
                if type(a) is P.Observe:
                    reply = reader.read(self.look('Lift' in self.after or 'Lower' in self.after))
                    self.log('reading', decision=reply.decision, reason=reply.reason, top=reply.top, valid=reply.valid)
                else:
                    reply = None; self.act(a)
        except StopIteration as stop:
            verdict = stop.value
        self.after.append('end'); self.look()   # kept as evidence, never judged
        return verdict

    def rehearse(self):
        """Stage 3: a real release and lift with pictures. Used for calibration. No verdict."""
        self.open(); self.after = ['Open']; self.look()
        self.act(P.Lift(self.motion['test_lift_mm'], 0, 0)); self.look(True)
        self.act(P.Lower()); self.look(True)

    def go(self):
        begun = None
        try:
            self.link.connect(); self.log('connected in simulation mode, items match target.json')
            begun = self.clock.now()
            self.info['simulation_id'] = self.link.start(self.limit)
            self.deadline = self.clock.now()+self.limit-30      # leave time to stop cleanly
            self.save_info(); self.log('simulation started')
            self.place()
            self.info['verdict'] = self.rehearse() if self.kind == 'trial' else self.decide()
            self.info['status'] = 'finished'
        except BaseException as exc:                   # Ctrl-C included: always stop the simulation, always keep the files
            self.info.update(status='stopped', stopped_by=f'{type(exc).__name__}: {plain(exc)}')
            if not isinstance(exc, Exception):
                self.log('interrupted')
        finally:
            try:
                self.link.stop()
                self.info['simulation_stopped'] = True
            except BaseException as exc:
                self.info.update(status='stopped', simulation_stopped=False, stopped_by=f'{self.info["stopped_by"] or ""} | {plain(exc)}'.strip(' |'))
            self.info.update(end=self.stamp(), simulation_s=round(self.clock.now()-begun, 1) if begun else 0.,
                             rejected_joint_messages=self.link.rejected, missing=self.missing())
            self.save_info()
            files = sorted(f for f in self.out.iterdir() if f.name != 'SHA256.json')
            (self.out/'SHA256.json').write_text(json.dumps({f.name: sha(f) for f in files}, indent=1)+'\n')
        return self.info

    def missing(self):
        need = {'joints.jsonl': 'measured joints', 'commands.jsonl': 'commands', 'block.jsonl': 'block position', 'looks.jsonl': 'pictures'}
        return [v for k, v in need.items() if not (self.out/k).exists()]+['camera capture time']


def decode(data, any_size=False):
    im, want = Image.open(io.BytesIO(data)).convert('RGB'), E.FRAME_SHAPE[1::-1]
    if im.size == HOSTED_SIZE:
        im = im.resize(want, Image.Resampling.BICUBIC)      # the check works at 720 x 480. The file saved is the original
    if im.size != want and not any_size:
        raise Abort(f'picture is {im.size[0]} x {im.size[1]}, expected 720 x 480 or 640 x 426')
    return np.asarray(im)


def same(a, b):
    """No visible change between two pictures, at quarter size, with room for compression noise."""
    if a.shape != b.shape:
        return False
    a, b = (x[::4, ::4].astype(np.int16).sum(2) for x in (a, b))
    return int((abs(a-b) > 75).sum()) < 12


# ---- order, budget, frozen files -----------------------------------------------------------------
def check_plan(plan, here=HERE):
    for name, digest in plan['files'].items():
        if sha(here/name) != digest:
            raise Abort(f'{name} changed after the plan was frozen')


def next_folder(plan, root, which, repeat, checked=False):
    """Folder for this run. Enforces the order, one repeat after an error, and the total time."""
    used, info = plan.get('spent_s', 0.), {}
    for f in sorted(root.glob('*/run.json')):
        r = info[f.parent.name] = json.loads(f.read_text())
        s = r['simulation_s']
        used += s if s is not None else LIMIT_S['trial']           # killed mid-run: assume the worst
        if r['simulation_stopped'] is not True and not checked:
            raise Abort(f'{f.parent.name} did not confirm that its simulation stopped. Check in the browser, then add --checked-browser')
    limit = LIMIT_S['trial' if which == 'trial' else 'episode']
    if used+limit > TOTAL_S:
        raise Abort(f'{used/60:.1f} minutes already used. This run could pass the {TOTAL_S/60:.0f} minute total')
    name = 'trial' if which == 'trial' else f'run_{which}'
    if which == 'trial':
        episode = dict(id='trial', condition='trial')
    else:
        episode = plan['episodes'][int(which)-1]
        before = 'trial' if which == '1' else f'run_{int(which)-1}'
        if before not in info:
            raise Abort(f'run {before} first')
    if repeat:
        if info.get(name, {}).get('status') != 'stopped':
            raise Abort('a repeat is only for a run that stopped on an error')
        name += '_repeat'
    if (root/name).exists():
        raise Abort(f'{name} already exists. Results are never replaced')
    return root/name, episode


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('which', choices=['trial', *'123456']); p.add_argument('--repeat', action='store_true')
    p.add_argument('--use-credits', action='store_true', help='required: this starts a billed simulation')
    p.add_argument('--checked-browser', action='store_true', help='you looked, and no simulation is running')
    a = p.parse_args()
    try:
        plan = json.loads((HERE/'plan.json').read_text()); check_plan(plan)
        target = json.loads((HERE/'target.json').read_text())
        calibration = None if a.which == 'trial' else HERE/'calibration_hosted.json'
        if calibration and not calibration.exists():
            raise Abort('run the trial and calibrate.py first')
        if not a.use_credits:
            raise Abort('add --use-credits to confirm that this may start a billed simulation')
        if not os.getenv('CYBERWAVE_API_KEY'):
            raise Abort('set CYBERWAVE_API_KEY in this terminal. Do not paste it into chat')
        folder, episode = next_folder(plan, ROOT, a.which, a.repeat, a.checked_browser)
        import cyberwave
        if cyberwave.__version__ != SDK:
            raise Abort(f'cyberwave {cyberwave.__version__} is installed, this was written for {SDK}')
        cw = cyberwave.Cyberwave(mode='simulation', environment_id=target['environment_id'])
    except (Abort, FileNotFoundError) as exc:
        raise SystemExit(f'Not started: {exc}')
    try:
        info = Run(cw, target, episode, folder, RealClock, 'Cyberwave hosted simulation', calibration).go()
    finally:
        cw.disconnect()
    print(json.dumps({k: info[k] for k in ('status', 'verdict', 'stopped_by', 'simulation_stopped', 'simulation_s', 'missing')}, indent=1))
    raise SystemExit(0 if info['status'] == 'finished' and info['simulation_stopped'] else 1)


if __name__ == '__main__':
    main()
