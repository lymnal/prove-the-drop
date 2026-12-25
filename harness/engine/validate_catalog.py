"""Local only. No API calls or credentials. Run all commands in the project directory."""
import json,hashlib,sys,argparse,multiprocessing as mp
from pathlib import Path
import numpy as np
import transfer as tr, camera, catalog_arm as ca
import fixture as F
from hard_failures import PLAN
from experiment import dump
from pick_place import GRASP_POINT
def design(seed):
    rng=np.random.default_rng(seed)
    for r in tr.design():
        r.update(seed=int(rng.integers(2**31)),offset=rng.uniform([-11,-16,-11],[11,16,11]).round(4).tolist(),
                 z=float(rng.uniform(25.9,27.2)),gap=float(rng.uniform(1,1.65)))
        yield r
def init():
    global model,cam
    import lift_bench
    lift_bench.initialize()
    model=ca.model('pads')
    cam=tr.ex.Cameras(model)
def trial(r):
    model.eq_solref[0,0]=r['tau']
    F.hf.LOW_Z=r['z']/1000
    e=tr.ex.setup(model,r)
    tr.ex.perform(e)
    before=F.score(e)
    inject=r['condition']=='adhesion' and before['success']
    if inject:F.attach(e,r['gap']/1000)
    first=tr.sense(e,cam,r,1)
    initial=F.score(e)
    arms={k:tr.play(e,cam,r,first,k) for k in tr.POLICIES}
    assert F.score(e)==initial
    assert arms['return']['observations']==arms['stop_high']['observations']
    return dict(case=r,before_injection=before,injected=inject,initial=initial,first=first,arms=arms)
def checksum(files):
    return {f:hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in files}
def report(folder):
    plan=json.loads((folder/'plan.json').read_text())
    assert checksum(plan['files'])==plan['files']
    rows=list(map(json.loads,(folder/'ledger.jsonl').read_text().splitlines()))
    assert [r['case'] for r in rows]==plan['cases']
    tr.write(folder,rows)
    checks=dict(total=len(rows),inj_count=sum(r['injected'] for r in rows),skip_ids=[r['case']['id'] for r in rows if r['case']['condition']=='adhesion' and not r['injected']],
       recovered_support=sum(r['arms']['return']['supported'] and not r['arms']['stop_high']['supported'] for r in rows),
       lost_support=sum(not r['arms']['return']['supported'] and r['arms']['stop_high']['supported'] for r in rows),
       false_ids=[r['case']['id'] for r in rows if r['arms']['return']['wrong']])
    dump(folder/'checks.json',checks)
    print(checks)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--workers',type=int,default=4)
    a=p.parse_args()
    tr.ex.validate();ca.verify()
    rows=list(design(71538011))
    a.folder.mkdir()
    dump(a.folder/'plan.json',dict(seed=71538011,cases=rows,source=ca.PIN,hosted=False,engine=tr.mj.__version__,
         method='Adapted CybModSO101 URDF, station B. Same four policies and classifier. Inject an attachment only after successful placement. Retain all attempts. Count supported separately from verified. Fresh poses and sensor seeds, same synthetic fault grid.',
         files=checksum(['catalog_arm.py','catalog_sources.json','validate_catalog.py','station.py','transfer.py','approach.py','separation.py','lift_bench.py','score_release.py','fixture.py','frozen.json'])))
    camera.compile_renderer()
    with (a.folder/'ledger.jsonl').open('x') as log, mp.get_context('spawn').Pool(a.workers,initializer=init) as pool:
        for row in pool.imap(trial,rows): print(json.dumps(row,allow_nan=False),file=log,flush=True)
    report(a.folder)
