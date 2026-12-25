"""What-if rehearsals on the exported scene: light, grip, motors, timestep, block weight. About a minute."""
import sys; from pathlib import Path; H=Path(__file__).resolve().parents[1]; sys.path[:0]=[str(H),str(H/'tests'),str(H.parent/'study')]
import json, re, tempfile, contextlib, io
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
def tweak(kind,k):
    import exported, mujoco as mj
    def f(m):
        solid=[i for i in range(m.ngeom) if m.geom_contype[i]]; block=m.body('block').id
        if kind=='light': exported.light(m,k)
        if kind=='friction': m.geom_friction[solid,0]=k
        if kind=='kp': m.actuator_gainprm[:,0]*=k; m.actuator_biasprm[:,1]*=k; m.actuator_biasprm[:,2]*=k**.5
        if kind=='force': m.actuator_forcerange[:]*=k
        if kind=='step': m.opt.timestep=k
        if kind=='mass': m.body_mass[block]*=k; m.body_inertia[block]*=k
    return f
def job(a):
    kind,k=a
    import rehearse as Q, exported
    s=exported.station(style='mujoco' if kind=='light' else 'study',tweak=tweak(kind,k)); o=io.StringIO(); root=Path(tempfile.mkdtemp())/'r'; end=''
    try:
        with contextlib.redirect_stdout(o): Q.main(root,s,'variation')
    except SystemExit as e: end=str(e)
    t=o.getvalue(); n=re.findall(r'(\d) of 6 planned',t); wrong=[l for l in t.splitlines() if 'WRONG' in l]
    why={json.loads(f.read_text())['stopped_by'] for f in root.glob('*/run.json')}-{None}
    return f'{kind:9}{k:<7} {n[0] if n else 0} of 6  wrong verdicts {len(wrong)}  {end} {"; ".join(why)[:150]}'
if __name__=='__main__':
    J=[('light',k) for k in (.3,.5,.7,1.5,2,3)]+[('friction',k) for k in (.2,.3,.4,.6,.7,1.)]+[('kp',k) for k in (.25,.5,2,4,20)]+[('force',k) for k in (.3,.5,.84,2)]+[('step',k) for k in (.001,.005)]+[('mass',k) for k in (2,4)]
    with ProcessPoolExecutor(8) as ex:
        for r in ex.map(job,J): print(r,flush=True)
