"""Archived inputs, original observation model. Comparison kept separate from fresh results."""
import lift_bench as lb
from lift_bench import ex,mp,Path,json,mj,F,score
import compare
def observe(e,cam,r,seq):
    step=compare.sense(e,cam,r,seq,e.data.time-.001,None)
    res=step['result']
    rgb=res['rgb']
    return dict(time=step['time_ms']/1000,z=F.observed_z(e),top=(rgb.get('side') or {}).get('top'),angle=step['angle_rad'],
                camera=rgb['decision'],decision=res['decision'],reason=res['reason'],action=step['action'])
def init():
    global variants
    lb.initialize()
    variants={'standard':(lb.model,lb.camera)}
    for label,half,mass in [('narrow',.013,.018),('wide',.017,.029)]:
        spec=mj.MjSpec.from_file(str(ex.SORT_SCENE))
        spec.add_equality(type=mj.mjtEq.mjEQ_WELD,objtype=mj.mjtObj.mjOBJ_BODY,name1='gripper',name2='block',active=False)
        block=spec.geom('block_geom')
        block.size[:]=[half,.03-half,.015]
        block.mass=mass
        model=spec.compile()
        variants[label]=(model,ex.Cameras(model))
    lb.sense=observe
def run(record):
    q=record['scenario']
    r=dict(q,z=q.get('height_mm',34),condition='ordinary',persistent=False,noisy=q['suite']=='shift')
    model,cam=variants[r.get('shape','standard')]
    e=F.prepare(model,r)
    f=observe(e,cam,r,1)
    truth=score(e)
    assert truth==record['steps'][0]['truth'] and f['decision']==record['steps'][0]['decisions']['combined']
    arms={name:lb.run_arm(name,e,cam,r,f,truth) for name in lb.ARMS}
    assert arms['existing']['final']==record['steps'][-1]['truth']
    assert arms['existing']['decision']==record['steps'][-1]['decisions']['combined']
    return dict(case=r,first=f,initial=truth,arms=arms)
if __name__=='__main__':
    from summarize_lift import stats
    import camera
    ex.validate()
    camera.compile_renderer()
    rows=list(map(json.loads,Path('evidence/trials.jsonl').read_text().splitlines()))
    out=Path('regression');out.mkdir()
    with (out/'ledger.jsonl').open('x') as fp,mp.get_context('spawn').Pool(4,initializer=init) as pool:
        for rec in pool.imap(run,rows):
            print(json.dumps(rec,allow_nan=False),file=fp,flush=True)
    rr=list(map(json.loads,(out/'ledger.jsonl').read_text().splitlines()))
    s={arm:stats(rr,arm) for arm in lb.ARMS}
    ex.dump(out/'summary.json',s)
    print(s)
