"""Policies as coroutines. They receive Readings and yield requests from a closed action list.

They hold no reference to the simulator, the environment, the trial record or the fault model.
tests/test_boundary.py enforces this statically and at run time.
"""
from dataclasses import dataclass
from math import dist

LIMIT_S = 5.0


@dataclass(frozen=True)
class Observe:
    pass


@dataclass(frozen=True)
class Open:              # open the jaw where the tool was last commanded
    settle: float = .25


@dataclass(frozen=True)
class Lift:              # vertical move above the release pose
    mm: float
    seconds: float
    settle: float


@dataclass(frozen=True)
class Lower:             # back to the release pose
    seconds: float = .65
    settle: float = .55


@dataclass(frozen=True)
class Wait:
    seconds: float


@dataclass(frozen=True)
class Retreat:           # hover, go home, settle
    pass


@dataclass(frozen=True)
class Config:
    """Everything tunable. The frozen copy lives in protocol.json."""
    reacquire: bool = True          # one repeat observation if evidence is stale, lost or unreadable
    reacquire_wait: float = .10
    ambiguous_gap_px: float = 10.   # a contained block at most this far above rest may be reopened in place
    probe_mm: float = 30.
    probe_s: float = .65
    probe_settle: float = .55
    edge_px: float = 4.             # largest edge motion that still counts as staying put
    alive_check: bool = False       # require the side image itself to change while the arm moves
    tug: bool = False               # one faster second test after the block visibly follows
    tug_mm: float = 45.
    tug_s: float = .30
    tug_settle: float = .50


def over_tray(reading, center):
    """Same measured-pose gate as approach.inspect_release."""
    return reading.xyz is not None and dist(reading.xyz[:2], center) <= .025 and .015 <= reading.xyz[2] <= .045


def moved_mm(a, b):
    return None if a.xyz is None or b.xyz is None else 1000*(b.xyz[2]-a.xyz[2])


def rise_px(a, b):
    return None if a.top is None or b.top is None else a.top-b.top


def separated(low, high, mm=30., limit=4., window=1.25):
    """separation.verify_separation, with the lift height as a parameter."""
    if low.decision != 'done' or high.decision != 'done' or not 0 < high.t-low.t <= window+1e-6:
        return False
    travel, rise = moved_mm(low, high), rise_px(low, high)
    return travel is not None and abs(travel-mm) <= 5 and rise is not None and abs(rise) <= limit


def alive(low, high):
    """The hand moved, so a live side view has to look different. A frozen feed does not."""
    if low.alive is None or high.alive is None:
        return False
    return int((abs(high.alive-low.alive) > 25).sum()) >= 40


# ---- existing policies ---------------------------------------------------------------------------
def static(first, cal, center):
    return first.decision
    yield


def wait(first, cal, center):
    """Same clock time as the standard probe, no motion."""
    yield Wait(2.1)
    return (yield Observe()).decision


def blind(first, cal, center):
    yield Open(settle=0.)
    yield Retreat()
    return (yield Observe()).decision


def blind_retry(first, cal, center):
    """Blind retreat with the same repeat observation the proposed policy gets. The fair rival."""
    yield Open(settle=0.)
    yield Retreat()
    r = yield Observe()
    if not r.valid:
        yield Wait(.10)
        r = yield Observe()
    return r.decision


def _probe(first, cal, center, back):
    if first.decision != 'done':
        return first.decision
    if not over_tray(first, center):
        return 'review'
    yield Open()
    low = yield Observe()
    if low.decision != 'done':
        return 'review'
    yield Lift(30., .65, .55)
    high = yield Observe()
    if separated(low, high, limit=4.*cal.scale):
        return 'done'
    if back:
        yield Lower()
    return 'review'


def stop_high(first, cal, center):
    return (yield from _probe(first, cal, center, False))


def lift_return(first, cal, center):
    return (yield from _probe(first, cal, center, True))


def forced_probe(first, cal, center):
    """Not a policy. One fixed trajectory for every state, for the evidence comparison."""
    yield Open()
    yield Observe()
    yield Lift(30., .65, .55)
    yield Observe()
    return 'review'


# ---- proposed ------------------------------------------------------------------------------------
def adaptive(first, cal, center, cfg=Config()):
    spare = cfg.reacquire          # one repeat observation per trial
    s = cal.scale

    def look():
        nonlocal spare
        r = yield Observe()
        if not r.valid and spare:
            spare = False
            yield Wait(cfg.reacquire_wait)
            r = yield Observe()
        return r

    def ambiguous(r):
        if not (r.valid and r.contained and r.gap is not None):
            return False
        if r.reason == 'release not confirmed by gripper':      # an honest closed jaw
            return -3*s <= r.gap <= cfg.ambiguous_gap_px*s
        return (r.reason in ('uncertain height', 'block above resting height')
                and 3*s < r.gap <= cfg.ambiguous_gap_px*s)
    now = first
    if not now.valid and spare:
        spare = False
        yield Wait(cfg.reacquire_wait)
        now = yield Observe()
    if now.decision != 'done' and not ambiguous(now):
        return now.decision
    if not over_tray(now, center):
        return 'review'

    yield Open()
    low = yield from look()
    if low.decision != 'done':
        return 'review'
    yield Lift(cfg.probe_mm, cfg.probe_s, cfg.probe_settle)
    high = yield from look()

    def passes(a, b, mm):
        return (separated(a, b, mm, cfg.edge_px*s, 1.45)
                and (not cfg.alive_check or alive(a, b)))
    if passes(low, high, cfg.probe_mm):
        return 'done'
    rise = rise_px(low, high)
    follows = high.valid and rise is not None and rise > cfg.edge_px*s
    yield Lower(.65, .20 if cfg.tug and follows else .55)
    if not (cfg.tug and follows):
        return 'review'
    low = yield Observe()                       # no spare here: the clock is nearly used up
    if low.decision != 'done' or not over_tray(low, center):
        return 'review'
    yield Lift(cfg.tug_mm, cfg.tug_s, cfg.tug_settle)
    high = yield Observe()
    if passes(low, high, cfg.tug_mm):
        return 'done'
    yield Lower(.65, .45)
    return 'review'


BASELINES = dict(static=static, wait=wait, blind=blind, blind_retry=blind_retry, stop_high=stop_high, lift_return=lift_return)
