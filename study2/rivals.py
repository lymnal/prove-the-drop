"""The partial-retreat rival. Same readings, same closed action list and same repeat look as the lift test.

It opens, backs straight up only partway so the hand stays over the tray, and looks. It keeps no 'before' picture:
the verdict is the single reading from up there, exactly how blind_retry decides from home.
"""
from dataclasses import dataclass
from policies import Lift, Lower, Observe, Open, Wait


@dataclass(frozen=True)
class Partial:
    mm: float = 52.
    seconds: float = .8
    settle: float = .4
    open_settle: float = 0.
    lower: bool = True          # if not approved, put the hand (and anything stuck to it) back over the tray


def partial(first, cal, center, cfg=Partial()):
    yield Open(settle=cfg.open_settle)
    yield Lift(cfg.mm, cfg.seconds, cfg.settle)
    r = yield Observe()
    if not r.valid:
        yield Wait(.10)
        r = yield Observe()
    if r.decision != 'done' and cfg.lower:
        yield Lower()
    return r.decision
