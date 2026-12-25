"""Short, offline integration check, including two unsuccessful contact configurations."""
import json
from pathlib import Path
import camera, catalog_arm as ca, validate_catalog as bench
from transfer import mj,ex
import fixture as F
from hard_failures import PLAN

def pilot(m,case):
    F.hf.LOW_Z=case['z']/1000
    e=ex.setup(m,case)
    contacts=[]
    for step in PLAN(case['target']):
        if e.call(step)!='OK':raise RuntimeError('Motion failed')
        pairs=[{m.body(int(m.geom_bodyid[g])).name for g in c.geom} for c in e.data.contact]
        if {'base','shoulder'} in pairs:contacts.append(step['skill'])
    e.settle(1.5)
    return dict(base_shoulder_contact_after=contacts,placed=F.score(e)['success'],
                block_xyz=e.data.body('block').xpos.round(5).tolist())

def main():
    ex.validate()
    ca.verify()
    rows=list(map(json.loads,Path('catalog_run/ledger.jsonl').read_text().splitlines()))
    raw,_=ca.source()
    case=rows[4]['case']
    tests={variant:pilot(ca.model(variant),case) for variant in ['native','mount','pads']}
    result=dict(source=ca.PIN['commit'],hosted=False,joint_count=raw.nq,
        original_actuators=raw.nu,verified_mesh_files=len(ca.PIN['meshes']),
        trial_5_contact_configs=tests)
    print(json.dumps(result,indent=2))
    if not tests['pads']['placed']:raise RuntimeError('Adapted arm failed placement')
    camera.compile_renderer()
    bench.init()
    for i in (5,182,222):
        r=rows[i-1]
        run=bench.trial(r['case'])
        # Compare output labels exactly and permit small floating-point differences in observations.
        for p,a in run['arms'].items():
            for key in ['verified','wrong','supported','bond','verdict','seconds']:
                if a[key]!=r['arms'][p][key]:raise RuntimeError(f'{i} / {p} / {key} changed')
            if [o['top'] for o in a['observations']]!=[o['top'] for o in r['arms'][p]['observations']]:
                raise RuntimeError(f'{i} / {p} / edge changed')
        print(f"Case {i} matched all four policies. Lift-and-lower verdict = {run['arms']['return']['verdict']}")
if __name__=='__main__':main()
