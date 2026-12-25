"""Calibrate every (layout, block) cell from known placements. Same procedure and seed as ../study/calibrate.py.

    python calibrate2.py            writes calibration_<layout>_<block>.json. No release policy runs here.
"""
import json, multiprocessing as mp
import numpy as np
import bench2 as X
import calibrate as C
from design2 import raise_mm


def cell(a):
    layout, block = a
    name = X.cal_name(layout, block)
    X.B.Station = lambda _: X.Station(layout, block)
    low, base = X.B.ex.setup, raise_mm(block)
    def setup(m, case, cls):
        X.B.hf.LOW_Z = (case['z']+base)/1000        # same clearance under the block as the frozen study
        return low(m, case, cls)
    X.B.ex.setup = setup
    out, px = C.main(name)
    (X.HERE/f'calibration_{name}.json').write_text(json.dumps(dict(out, px_per_mm=px)))
    return name


if __name__ == '__main__':
    todo = [c for c in X.CELLS if X.cal_name(*c) not in 'BC']
    with mp.get_context('spawn').Pool(7) as p:
        for n in p.imap_unordered(cell, todo): print('ok', n, flush=True)
