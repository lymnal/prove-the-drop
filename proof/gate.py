"""Portable decision on measured features only. No imports from a robot or simulator."""
from dataclasses import dataclass
from math import isfinite

@dataclass(frozen=True)
class Evidence:
    over_tray: bool
    post_valid: bool
    post_approved: bool
    lift_mm: float | None
    interval_s: float
    side_delta: int | None
    desk_delta: int | None

@dataclass(frozen=True)
class Decision:
    verdict: str
    reason: str

def number(x):
    return type(x) in (float, int) and isfinite(x)

def verify_release(e: Evidence, *, window_s: float, target_mm=52, require_desk=True) -> Decision:
    """Abstain on insufficient evidence. Never commands motion.

    Target and window are part of the calling experiment, never inferred from the result.
    Motion counts are changed luminance samples out of 180 x 120 per view.
    """
    def review(why):
        return Decision('review', why)
    if not isinstance(e, Evidence) or e.over_tray is not True:
        return review('Start outside calibrated tray')
    if not number(window_s) or not 0 < window_s <= 45 or not number(e.interval_s) or not 0 < e.interval_s <= window_s:
        return review('Timing outside limits')
    if not number(target_mm) or target_mm not in (52, 80) or not number(e.lift_mm) or abs(e.lift_mm-target_mm) > 5:
        return review('Lift unconfirmed')
    if e.post_valid is not True or e.post_approved is not True:
        return review('Placement unconfirmed')
    if type(require_desk) is not bool:
        return review('Invalid view policy')
    for key, count in [('Side', e.side_delta), ('Desk', e.desk_delta)]:
        if key == 'Desk' and not require_desk:
            continue
        if type(count) is not int or not 40 <= count <= 21600:
            return review(key+' movement unconfirmed')
    return Decision('done','Release supported')
