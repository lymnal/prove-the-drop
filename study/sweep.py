"""How soft can a bond be before a vertical lift stops noticing it? Dev only, persistent bonds that never break.

    python sweep.py OUT.json
"""
import json, multiprocessing as mp, sys
import numpy as np
import design
HEIGHTS = (30, 45, 52)


def job(a):
    layout, tau, i = a
    import bench as B, policies as P, run
    s = run._S.get(layout) or B.Station(layout); run._S.clear(); run._S[layout] = s
    c = design.case(np.random.default_rng([4242, i]), i, layout, 'adhesion' if tau else 'park')
    c.update(tau=tau or .01, break_mm=None, persistent=bool(tau)); c['sensor'].update(occlude='none', p_blip=0., p_late=0.)
    t = B.Trial(s, c); out = []
    for mm in HEIGHTS:
        T = dict([(30, .65), (45, .75), (52, .80)])[mm]
        def g(first, cal, center):
            yield P.Open(); yield P.Observe(); yield P.Lift(mm, T, 1.2-T); yield P.Observe(); return 'review'
        a, _ = t.run(f'lift{mm}', g)
        if a['refused']:
            out.append(dict(layout=layout, tau=tau, i=i, mm=mm, refused=a['refused'])); continue
        lo, hi = a['readings'][1:]
        out.append(dict(layout=layout, tau=tau, i=i, mm=mm, rise=None if None in (lo['top'], hi['top']) else lo['top']-hi['top'],
                        travel=1000*(hi['z']-lo['z']), low=lo['decision'], high=hi['decision'], bond=a['bond'], supported=a['supported'],
                        load=a['physics']['min_floor_N'], refused=a['refused'], scale=t.cal.scale))
    return out


if __name__ == '__main__':
    taus = [0, .16, .20, .22, .24, .26, .28, .30, .32, .34, .38]
    jobs = [(L, t, i) for L in 'BC' for t in taus for i in range(6)]
    with mp.get_context('spawn').Pool(7) as p: rows = sum(p.map(job, jobs, chunksize=3), [])
    json.dump(rows, open(sys.argv[1], 'w'))
    for mm in HEIGHTS:
        print('lift', mm)
        for t in taus:
            r = [x for x in rows if x['tau'] == t and x['mm'] == mm]
            bad = sum(bool(x['refused']) for x in r); r = [x for x in r if not x['refused']]
            print(f"  tau {t:.2f}  rise px {sorted(x['rise'] for x in r if x['rise'] is not None)[::3]}  approve@4px {sum(x['low']==x['high']=='done' and abs(x['rise'])<=4*x['scale'] and abs(x['travel']-mm)<=5 for x in r)}/{len(r)}  floor N {np.mean([x['load'] for x in r]):.3f} refused {bad} travel err {max(abs(x['travel']-mm) for x in r):.2f}")
