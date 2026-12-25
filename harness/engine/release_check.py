"""Simulation policy. Only RGB frames, measured joint telemetry and a release request enter here."""
from dataclasses import dataclass
from math import isfinite
import secrets

from cyberwave_bridge import Source
from recorder import Session, begin
from verifier import DESK, SIDE, locate

# SO-101 fixture only. The commanded open pose is 0.55 radians.
# No contact state, trial label, requested actuator value or object pose enters this policy.
OPEN_RAD = 0.55
OPEN_TOL = 0.05
MAX_AGE_MS = 250
MAX_SKEW_MS = 80


@dataclass(frozen=True)
class Encoder:
    attempt: str
    acquisition_id: int
    captured_ms: float
    angle_rad: float


def numeric(value):
    return type(value) in (int, float) and isfinite(value)


def is_open(angle):
    return numeric(angle) and abs(angle - OPEN_RAD) <= OPEN_TOL


def evaluate(rgb, jaw, target, *, retry_available):
    """The caller validates telemetry time and identity before fusion."""
    result = dict(rgb=rgb, decision=rgb["decision"], reason=rgb["reason"], retry=False)
    desk, side = rgb.get("desk"), rgb.get("side")
    if jaw is None:
        return dict(result, decision="review", reason="missing or invalid encoder evidence")
    if is_open(jaw.angle_rad):
        return result
    # A closed jaw contradicts completion, but it does not prove a block is grasped.
    # A narrow contradiction band also covers ambiguous 4-6 pixel gaps.
    if (rgb["decision"] == "review" and rgb["reason"] != "uncertain height"):
        return result
    if not desk or not side or target not in DESK:
        return result if rgb["decision"] == "miss" else dict(
            result, decision="review", reason="insufficient views")
    x, y = DESK[target]
    centered = (abs(desk["x"]-x) <= 20 and abs(desk["y"]-y) <= 20
                and abs(side["x"]-SIDE[target]) <= 26)
    eligible = (centered and -3 <= rgb.get("gap_px", -100) <= 18
                and 0.0 <= jaw.angle_rad <= 0.25)
    if eligible:
        return dict(result, decision="miss", reason="release not confirmed by gripper",
                    retry=retry_available)
    if rgb["decision"] == "done":
        return dict(result, decision="review", reason="jaw inconsistent with open pose")
    return result


class Evidence:
    """One trusted in-process producer per simulation reset. Never reuse across clocks."""
    def __init__(self, *, calibrated=False):
        key = secrets.token_bytes(32)
        self._producer_key = key
        self.session = Session(key)
        self.views = {v: Source(v, key, calibrated=calibrated) for v in ("desk","side")}
        self.calibrated = calibrated
        self.last_id = self.last_ms = -1
        self.pending = None
        self.retry_target = None
        self.started = False
        self.retried = False
        self.last_decision_ms = -1

    def request(self, target, release_ms):
        if self.pending or target not in DESK or not numeric(release_ms) or release_ms < 0:
            raise ValueError("Invalid release request")
        if self.started:
            if self.retried or self.retry_target != target or release_ms <= self.last_decision_ms:
                raise ValueError("No valid retry for this attempt")
            self.retried = True
        self.started = True
        self.retry_target = None
        self.pending = begin(target, release_ms)
        return self.pending

    def ingest(self, view, sample):
        if self.pending is None:
            return None
        return self.views[view].ingest(sample, self.pending)

    def decide(self, req, desk, sides, jaw, now_ms):
        if self.pending is None or self.pending != req:
            return dict(decision="review", reason="unknown or reused request", retry=False)
        self.pending = None
        if not self.calibrated or not numeric(now_ms) or now_ms <= req.release_ms:
            return dict(decision="review", reason="invalid clock or calibration", retry=False)
        self.last_decision_ms = now_ms
        rgb = self.session.decide(req, desk, lambda i: sides[i] if i < len(sides) else None, now_ms)
        # Compare to the timestamps of the frames actually used, including a second capture.
        times = []
        if rgb.get("desk"):
            times.append(desk[0].captured_ms)
        if rgb.get("side"):
            times.append(sides[rgb["requested"]-1][0].captured_ms)
        valid = (isinstance(jaw, Encoder) and jaw.attempt == req.nonce
                 and type(jaw.acquisition_id) is int and jaw.acquisition_id > self.last_id
                 and numeric(jaw.captured_ms) and jaw.captured_ms > self.last_ms
                 and req.release_ms < jaw.captured_ms <= now_ms
                 and now_ms-jaw.captured_ms <= MAX_AGE_MS
                 and all(abs(jaw.captured_ms-t) <= MAX_SKEW_MS for t in times)
                 and numeric(jaw.angle_rad) and -0.175 <= jaw.angle_rad <= 1.746)
        if valid:
            self.last_id, self.last_ms = jaw.acquisition_id, jaw.captured_ms
        out = evaluate(rgb, jaw if valid else None, req.target, retry_available=not self.retried)
        # For an out-of-tray miss the original verifier short-circuits after
        # the desk view. Independently require fresh corroboration before motion.
        if valid and rgb["reason"] == "outside target footprint":
            from recorder import tag
            from verifier import valid as current
            import hmac
            for pair in sides[:2]:
                if pair is None:
                    continue
                try:
                    frame, signature = pair
                    if (hmac.compare_digest(signature,tag(frame,req,self._producer_key))
                        and current(frame,'side',req.nonce,req.release_ms,now_ms)
                        and abs(frame.captured_ms-jaw.captured_ms)<=MAX_SKEW_MS
                        and abs(frame.captured_ms-desk[0].captured_ms)<=MAX_SKEW_MS):
                        out['repick_side']=locate(frame.image,'side')
                        break
                except (ValueError,AttributeError,TypeError):
                    continue
        if out["retry"]:
            self.retry_target = req.target
        return out
