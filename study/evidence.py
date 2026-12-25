"""Verifier side of the boundary: raw sensor packets in, readings out.

Imports no simulator. Everything here could run on a real rig: RGB frames, encoder angles, clocks, a
calibration file and forward kinematics of the arm's own joints. The decision rule is the original
verifier.py + release_check.py rule with its station constants moved into Calibration
(tests/test_equivalence.py checks it against the original code).
"""
from dataclasses import dataclass, field
from math import isfinite
from typing import Optional
import numpy as np
from PIL import Image, ImageFilter

OPEN_RAD, OPEN_TOL = 0.55, 0.05
MAX_AGE_S, MAX_SKEW_S = 0.250, 0.080
FRAME_SHAPE = (480, 720, 3)


@dataclass(frozen=True)
class Frame:
    image: np.ndarray
    t: float            # capture time stamped by the camera
    seq: int


@dataclass(frozen=True)
class Packet:
    """The complete set of things a policy may see at one decision instant."""
    desk: Optional[Frame]
    side: Optional[Frame]
    jaw: float                  # gripper encoder, rad
    joints: tuple               # five arm encoders, rad
    t_enc: float
    now: float


@dataclass(frozen=True)
class Calibration:
    name: str
    desk: dict                  # target -> (x, y) of a resting block
    side: dict                  # target -> x of a resting block
    top: dict                   # target -> side-view row of a resting block's top edge
    bottom: dict
    scale: float                # side-view px per mm, relative to station B
    centers: dict               # target -> tray centre in the robot frame, m
    corner: dict                # view -> pixel of the tray corner used for registration
    patches: dict = field(repr=False, default_factory=dict)   # view -> 24x24x3 uint8


@dataclass(frozen=True)
class Reading:
    t: float
    camera: str                 # camera-only decision
    decision: str               # camera + jaw encoder decision
    reason: str
    jaw: Optional[float]
    xyz: Optional[tuple]        # tool point from arm encoders, m
    top: Optional[float]
    gap: Optional[float]
    contained: bool             # block seen near the target centre in both views
    valid: bool                 # frames and encoder fresh, in order, in sync, block located
    alive: Optional[np.ndarray] = field(repr=False, default=None)   # registered side image, small


def _mask(im):
    r, g, b = np.asarray(im, dtype='int16').transpose(2, 0, 1)
    return ((b-r > 55) & (b-g > 35) & (b > 100)) | ((r-g > 60) & (g-b > 17) & (r > 115) & (g < 175))


def _measure(im):
    m = _mask(im)
    core = m[1:-1, 1:-1] & m[:-2, 1:-1] & m[2:, 1:-1] & m[1:-1, :-2] & m[1:-1, 2:]
    m = m & (np.pad(core, 1) | np.pad(core, ((0, 2), (1, 1))) | np.pad(core, ((2, 0), (1, 1)))
             | np.pad(core, ((1, 1), (0, 2))) | np.pad(core, ((1, 1), (2, 0))))
    y, x = np.where(m)
    if len(x) < 20:
        return None
    return tuple(round(float(v), 1) for v in (len(y), np.median(x), np.median(y), np.percentile(x, 5),
                 np.percentile(x, 95), np.percentile(y, 3), np.percentile(y, 97)))


def _blur(patch, radius):
    return np.asarray(Image.fromarray(patch).filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32)


def align(im, patch, corner):
    """Undo small camera shifts and exposure changes using a tray corner, never the block."""
    a, (x, y) = np.asarray(im), corner
    crop = a[y-28:y+28, x-28:x+28].astype(np.float32)
    z = np.lib.stride_tricks.sliding_window_view(crop, (24, 24), axis=(0, 1)).transpose(0, 1, 3, 4, 2)
    for radius in (0, 1.5):
        ref = _blur(patch, radius)
        gain = (z*ref).sum((2, 3, 4))/(ref*ref).sum()
        err = np.abs(z-ref*gain[:, :, None, None, None]).mean((2, 3, 4))
        i, j = np.unravel_index(err.argmin(), err.shape)
        k = float(gain[i, j])
        if err[i, j] <= 5:
            break
    if not .62 < k < 1.22 or err[i, j] > 5:
        return None
    out = im.transform(im.size, Image.Transform.AFFINE, (1, 0, int(j)-16, 0, 1, int(i)-16))
    return out.point([max(0, min(255, round(v/k))) for v in range(256)]*3)


def locate(image, patch, corner):
    im = align(image, patch, corner)
    if im is None:
        return None, None
    m = _measure(im)
    if m is None or not 150 <= m[0] <= 2600 or m[4]-m[3] > 70 or m[6]-m[5] > 65:
        return None, im
    return dict(zip(('pixels', 'x', 'y', 'left', 'right', 'top', 'bottom'), m)), im


def is_open(angle):
    return type(angle) in (int, float) and isfinite(angle) and abs(angle-OPEN_RAD) <= OPEN_TOL


class Reader:
    """One per trial. Keeps only sequence numbers and clocks between packets."""

    def __init__(self, cal, kinematics, target, t_release):
        if target not in cal.desk:
            raise ValueError('unknown target')
        self.cal, self.kin, self.target, self.t0 = cal, kinematics, target, t_release
        self.last = {'desk': (-1, -1.), 'side': (-1, -1.)}
        self.last_enc = -1.

    def _fresh(self, view, frame, now):
        if frame is None:
            return False
        im = frame.image
        if (type(im) is not np.ndarray or im.shape != FRAME_SHAPE or im.dtype != np.uint8
                or type(frame.seq) is not int or not isfinite(frame.t)):
            return False
        seq, t = self.last[view]
        if frame.seq <= seq or frame.t <= t or frame.t <= self.t0:
            return False
        self.last[view] = (frame.seq, frame.t)
        return 0 <= now-frame.t <= MAX_AGE_S

    def camera_only(self, p):
        c, info = self.cal, {}
        if not self._fresh('desk', p.desk, p.now):
            return dict(info, decision='review', reason='invalid desk evidence')
        d, _ = locate(Image.fromarray(p.desk.image), c.patches['desk'], c.corner['desk'])
        info['desk'] = d
        if not d:
            return dict(info, decision='review', reason='block obscured or ambiguous')
        x, y = c.desk[self.target]
        if abs(d['x']-x) > 35 or abs(d['y']-y) > 29:
            return dict(info, decision='miss', reason='outside target footprint')
        if not self._fresh('side', p.side, p.now) or abs(p.side.t-p.desk.t) > MAX_SKEW_S:
            return dict(info, decision='review', reason='no usable side evidence')
        s, aligned = locate(Image.fromarray(p.side.image), c.patches['side'], c.corner['side'])
        info['alive'] = None if aligned is None else np.asarray(aligned.convert('L').resize((180, 120)), np.int16)
        if not s:
            return dict(info, decision='review', reason='no usable side evidence')
        info['side'] = s
        if abs(s['x']-c.side[self.target]) > 51:
            return dict(info, decision='review', reason='views disagree on tray')
        gap = info['gap'] = round(c.top[self.target]-s['top'], 1)
        if gap >= 7*c.scale:
            return dict(info, decision='miss', reason='block above resting height')
        if abs(gap) <= 3*c.scale and abs(s['bottom']-c.bottom[self.target]) <= 3*c.scale:
            return dict(info, decision='done', reason='footprint and resting height agree')
        return dict(info, decision='review', reason='uncertain height')

    def read(self, p):
        c = self.cal
        rgb = self.camera_only(p)
        d, s, gap = rgb.get('desk'), rgb.get('side'), rgb.get('gap')
        used = [f.t for f, seen in ((p.desk, d), (p.side, s)) if seen]
        enc = (isfinite(p.t_enc) and p.t_enc > self.last_enc and 0 <= p.now-p.t_enc <= MAX_AGE_S
               and all(abs(p.t_enc-t) <= MAX_SKEW_S for t in used)
               and type(p.jaw) in (int, float) and isfinite(p.jaw) and -.175 <= p.jaw <= 1.746
               and len(p.joints) == 5 and all(isfinite(q) for q in p.joints))
        contained = bool(d and s and abs(d['x']-c.desk[self.target][0]) <= 20
                         and abs(d['y']-c.desk[self.target][1]) <= 20 and abs(s['x']-c.side[self.target]) <= 26)
        decision, reason = rgb['decision'], rgb['reason']
        if not enc:
            decision, reason = 'review', 'missing or invalid encoder evidence'
        elif not is_open(p.jaw) and not (decision == 'review' and reason != 'uncertain height'):
            if not d or not s:
                if decision != 'miss':
                    decision, reason = 'review', 'insufficient views'
            elif contained and -3*c.scale <= gap <= 18*c.scale and 0. <= p.jaw <= .25:
                decision, reason = 'miss', 'release not confirmed by gripper'
            elif decision == 'done':
                decision, reason = 'review', 'jaw inconsistent with open pose'
        if enc:
            self.last_enc = p.t_enc
        return Reading(t=p.now, camera=rgb['decision'], decision=decision, reason=reason,
                       jaw=p.jaw if enc else None, xyz=tuple(self.kin(p.joints)) if enc else None,
                       top=s['top'] if s else None, gap=gap, contained=contained,
                       valid=bool(enc and d and s), alive=rgb.get('alive'))
