"""Case generator. Every factor is drawn independently of every other one.

Primary families:   park (nothing wrong), jaw (hand never opened, encoder says open), adhesion (scripted bond).
Secondary families: jaw_true (hand never opened, encoder honest), frozen (bond plus a stuck side feed),
                    control (no injected fault, wide pose range).
"""
import numpy as np

SEEDS = dict(dev=314159, pilot=271828, holdout=20261221)
PRIMARY = dict(park=.30, jaw=.20, adhesion=.50)
SECONDARY = ('jaw_true', 'frozen', 'control')


def case(rng, ident, layout, family):
    wide = 1.5 if family == 'control' else 1.
    bond = family in ('adhesion', 'frozen')
    late = float(rng.choice([0., .04]))
    return dict(
        id=ident, layout=layout, family=family,
        kind='held_low' if family in ('jaw', 'jaw_true') else 'parked_low',
        # persistent: the open command does nothing (jaw) or the bond survives reopening (adhesion).
        persistent=bool(rng.uniform() < .5) if family not in ('park', 'control') else False,
        tau=float(np.exp(rng.uniform(np.log(.01), np.log(.30)))) if bond else .01,
        break_mm=(None if rng.uniform() < 1/3 else round(float(rng.uniform(3, 12)), 3)) if bond else None,
        gap=float(rng.uniform(1., 1.65)), z=float(rng.uniform(25.9, 27.2)),
        target=str(rng.choice(['red_tray', 'green_tray'])), color=str(rng.choice(['orange', 'blue'])),
        offset=(wide*rng.uniform([-11, -16, -11], [11, 16, 11])).round(4).tolist(),
        tray_mm=rng.uniform(-3, 3, 2).round(3).tolist(), seed=int(rng.integers(2**31)),
        sensor=dict(
            sigma=float(rng.uniform(0, 4)), shift_px=int(rng.integers(0, 9)), gain=float(rng.uniform(.72, 1.15)),
            cam_mm=dict(desk=rng.uniform(-2.5, 2.5, 3).round(3).tolist(), side=rng.uniform(-2.5, 2.5, 3).round(3).tolist()),
            occlude=str(rng.choice(['none', 'desk', 'side'], p=[.94, .03, .03])), p_blip=float(rng.choice([0., .05])),
            occ_px=[int(rng.integers(14, 61)), int(rng.integers(14, 61))],
            occ_at=rng.uniform(-40, 40, 2).round(1).tolist(),
            p_late=late, delay_ms=float(rng.uniform(0, 70)),
            jaw_sigma=float(rng.uniform(0, .015)), enc_sigma=float(rng.uniform(0, .002))))


def build(split, primary, secondary=0):
    """`primary` states split evenly over layouts, then `secondary` states per secondary family."""
    rng = np.random.default_rng(SEEDS[split])
    rows = []
    for layout in ('B', 'C'):
        n = primary//2
        counts = {k: round(n*v) for k, v in PRIMARY.items()}
        for family, k in counts.items():
            rows += [(layout, family)]*k
        for family in SECONDARY:
            rows += [(layout, family)]*(secondary//2)
    return [case(rng, i+1, *r) for i, r in enumerate(rows)]
