"""Rerun the full controller. Record simulated states without advancing evaluation copies."""
import json,sys
from pathlib import Path
import experiment as ex
from compare import episode
from PIL import Image

def film(folder):
    model=ex.mj.MjModel.from_xml_path(str(ex.SORT_SCENE))
    camera=ex.Cameras(model)
    for record in map(json.loads,Path('evidence/trials.jsonl').read_text().splitlines()):
        r=record['scenario']
        tag=r['suite']+str(r['id'])
        if tag not in ('original1','original8','height1'):continue
        out=folder/tag
        out.mkdir(parents=True,exist_ok=True)
        states=[]
        original=ex.mj.mj_step
        active=[]
        def record_step(m,d):
            original(m,d)
            if not active:active.append(d)
            if d is active[0] and round(d.time/m.opt.timestep)%10==0:
                states.append((float(d.time),d.qpos.copy()))
        ex.mj.mj_step=record_step
        try:
            actual=episode(r,model,camera)
        finally:
            ex.mj.mj_step=original
        assert actual==record
        d=ex.mj.MjData(model)
        for i,(t,q) in enumerate(states):
            d.qpos[:]=q
            ex.mj.mj_forward(model,d)
            for view in ('desk','side'):
                Image.fromarray(camera.render(d,view)).save(out/f'{view}{i:03}.png',compress_level=1)
        print(tag,len(states),flush=True)
if __name__=='__main__':film(Path(sys.argv[1]))
