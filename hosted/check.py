"""The 52 mm lift check, with time limits a network can meet. No simulator, no network.

Same reader, same steps, same thresholds as the frozen study. Two things differ: the three time limits, and one fixed
brightness factor per camera, set by calibrate.py because the hosted light is not ours. A factor of 1 changes nothing.
tests/test_check.py runs this with the study's own limits and compares every step with the frozen policy.
"""
import contextlib
import json
import sys
from dataclasses import dataclass, replace
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'study'))
import evidence as E                                   # noqa: E402
import policies as P                                   # noqa: E402

CONFIG = P.Config(**json.loads((HERE.parent/'study'/'candidate.json').read_text()))


@dataclass(frozen=True)
class Limits:
    age: float               # oldest picture or joint reading accepted, seconds
    skew: float              # largest gap between the two pictures
    window: float            # longest time between the two looks


STUDY = Limits(E.MAX_AGE_S, E.MAX_SKEW_S, 1.45)
HOSTED = Limits(5., 5., 45.)


@dataclass(frozen=True)
class Calibration(E.Calibration):
    gain: dict = None        # per camera, None: use pictures as they are


def brighten(image, gain):
    return image if gain == 1 else np.minimum(np.asarray(image, np.float32)*gain, 255).round().astype(np.uint8)


class Reader(E.Reader):
    def __init__(self, cal, kinematics, target, t_release, limits=HOSTED):
        super().__init__(cal, kinematics, target, t_release); self.limits = limits

    def read(self, packet):
        gain = getattr(self.cal, 'gain', None)
        if gain:
            packet = replace(packet, **{v: replace(f, image=brighten(f.image, gain[v])) for v in gain if (f := getattr(packet, v)) is not None})
        with _limits(self.limits):
            return super().read(packet)


@contextlib.contextmanager
def _limits(l):
    old = E.MAX_AGE_S, E.MAX_SKEW_S
    E.MAX_AGE_S, E.MAX_SKEW_S = l.age, l.skew
    try:
        yield
    finally:
        E.MAX_AGE_S, E.MAX_SKEW_S = old


def lift_check(first, cal, center, window=HOSTED.window, cfg=CONFIG):
    """policies.adaptive with the look-to-look time limit as a parameter."""
    spare, s = cfg.reacquire, cal.scale

    def look():
        nonlocal spare
        r = yield P.Observe()
        if not r.valid and spare:
            spare = False
            yield P.Wait(cfg.reacquire_wait)
            r = yield P.Observe()
        return r
    now = first
    if not now.valid and spare:
        spare = False
        yield P.Wait(cfg.reacquire_wait)
        now = yield P.Observe()
    if now.decision != 'done':
        near = now.valid and now.contained and now.gap is not None and now.gap <= cfg.ambiguous_gap_px*s
        shut = near and now.reason == 'release not confirmed by gripper' and now.gap >= -3*s
        high = near and now.reason in ('uncertain height', 'block above resting height') and now.gap > 3*s
        if not (shut or high):
            return now.decision
    if not P.over_tray(now, center):
        return 'review'
    yield P.Open()
    low = yield from look()
    if low.decision != 'done':
        return 'review'
    yield P.Lift(cfg.probe_mm, cfg.probe_s, cfg.probe_settle)
    high = yield from look()
    if P.separated(low, high, cfg.probe_mm, cfg.edge_px*s, window) and P.alive(low, high):
        return 'done'
    yield P.Lower(.65, .55)
    return 'review'


def load_calibration(path):
    z = json.loads(Path(path).read_text())
    gain = z.get('gain')
    z = {k: z[k] for k in ('name', 'desk', 'side', 'top', 'bottom', 'scale', 'centers', 'corner', 'patches')}
    z['patches'] = {k: np.array(v, np.uint8) for k, v in z['patches'].items()}
    tup = lambda d: {k: tuple(v) if isinstance(v, list) else v for k, v in d.items()}
    return Calibration(**{k: tup(v) if k in ('desk', 'side', 'top', 'bottom', 'centers', 'corner') else v for k, v in z.items()}, gain=gain)
