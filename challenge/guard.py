"""An experimental check. Only uses readings, calibration and commanded motion."""
from policies import Open, Lift, Wait, Lower, Observe, over_tray, moved_mm, alive


def guarded(first, cal, center):
    # Reuse the initial image already taken in all arms of this experiment.
    # Never interpret a repeated image with an advancing clock as a release.
    if first.alive is None or not over_tray(first, center):
        yield Wait(.10)
        first = yield Observe()
    if first.alive is None or not over_tray(first, center):
        return 'review'
    yield Open(settle=0.)
    yield Lift(52., .65, .25)
    high = yield Observe()
    if not high.valid:
        yield Wait(.10)
        high = yield Observe()
    travel = moved_mm(first, high)
    confirmed = (high.valid and high.decision == 'done'
                 and 0 < high.t - first.t <= 1.8
                 and travel is not None and abs(travel - 52.) <= 5.
                 and alive(first, high))
    if confirmed:
        return 'done'
    yield Lower()
    return 'review'
