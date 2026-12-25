"""How often does the first camera look recognise an ordinary, correct placement, per cell? No policy runs."""
import collections, multiprocessing as mp, sys
import numpy as np
import bench2 as X, design2
def job(cell):
    s = X.Station(*cell); rng = np.random.default_rng(5150); c = collections.Counter()
    for i in range(16):
        t = X.Trial(s, design2.case(rng, i, *cell, 'park')); r, _ = t.run('look', look); c[r['readings'][0]['reason']] += 1
    return cell, dict(c)
def look(first, cal, center):
    return first.decision
    yield
if __name__ == '__main__':
    with mp.get_context('spawn').Pool(7) as p:
        for r in p.imap(job, X.CELLS): print(*r, flush=True)
