"""Repeat the pilot inputs under the final XML compiler for an explicit sensitivity check."""
from pathlib import Path
import json
import compare
original=compare.protocol
def repeated():
    from numpy.random import default_rng
    rng=default_rng(197713)
    rows=[r for r in original() if r['suite']=='shift']
    for row in rows:
        row.update(seed=int(rng.integers(10**8)),offset=rng.uniform([-12,-17,-14],[12,17,14]).round(4).tolist(),
                   height_mm=int(rng.integers(27,37)),noise_seed=int(rng.integers(10**8)))
    return rows
if __name__=='__main__':
    import sys
    compare.protocol=repeated
    compare.run(Path(sys.argv[1]))
