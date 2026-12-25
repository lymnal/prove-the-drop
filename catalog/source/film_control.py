"""Two motion policies replayed from a single held-out state, without injected image noise."""
from lift_bench import *
import holdout, lift_bench as lb
from PIL import Image
out=Path('../liftShots')
out.mkdir(exist_ok=True)
row=list(map(json.loads,open('holdout/ledger.jsonl')))[129]
assert not row['case']['noisy']
import camera
camera.compile_renderer()
initialize()
m=lb.model
sets=[]
orig,old=F.clone,mj.mj_step
def bind(src):
    e=orig(src)
    sets.append((e.data,[e.data.qpos.copy()]))
    return e
def monitor(m,d):
    old(m,d)
    if sets and d is sets[-1][0]:sets[-1][1].append(d.qpos.copy())
F.clone,mj.mj_step=bind,monitor
try:assert holdout.run(row['case'])==row
finally:F.clone,mj.mj_step=orig,old
assert len(sets)==3
for i,case in [(0,1300),(2,1302)]:
    states=sets[i][1]
    print(case,len(states),flush=True)
    d=mj.MjData(m)
    for k in range((len(states)-1)//5+1):
        d.qpos[:]=states[5*k]
        mj.mj_forward(m,d)
        frame=lb.camera.render(d,'side',scale=4)
        Image.fromarray(frame[4*160:4*259,4*142:4*308]).save(out/f'{case}_{k}.png',compress_level=1)
