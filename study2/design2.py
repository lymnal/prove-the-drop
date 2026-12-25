"""Cases for the second study: the frozen generator, spread evenly over 3 layouts x 3 blocks.

`family` keeps its meaning. `set` says which question a state belongs to:
primary   the frozen study's mix.
stretch   bond states with softer bonds (44 to 99 mm under an ideal pull), the range the first holdout left out.
stuck     bond states whose side camera is already stuck before the first look. Chosen knowing it favours a test
          that compares two pictures, so it is descriptive only.
"""
import numpy as np
from bench2 import BLOCKS, CELLS
import design

SEEDS = dict(pilot2=161803, holdout2=20261223)
STRETCH = (.30, .45)


def raise_mm(block):
    return BLOCKS[block][2]-BLOCKS['std'][2]


def case(rng, ident, layout, block, name):
    kind = {'stretch': 'adhesion', 'stuck': 'frozen'}.get(name, name)
    c = design.case(rng, ident, layout, kind)
    if name == 'stretch':
        c['tau'] = float(rng.uniform(*STRETCH))
    c.update(block=block, set=name if name in ('stretch', 'stuck') else 'primary', stuck=name == 'stuck')
    c['z'] += raise_mm(block)               # the hand works higher over a taller block, same clearance below it
    return c


def build(split, per_cell, stretch_per_cell, stuck_per_cell):
    rng = np.random.default_rng(SEEDS[split]); rows = []
    for layout, block in CELLS:
        n = {k: round(per_cell*v) for k, v in design.PRIMARY.items()}
        assert sum(n.values()) == per_cell
        for family, k in [*n.items(), ('stretch', stretch_per_cell), ('stuck', stuck_per_cell)]:
            rows += [(layout, block, family)]*k
    return [case(rng, i+1, *r) for i, r in enumerate(rows)]
