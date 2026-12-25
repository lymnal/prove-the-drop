from fixture import *
from verifier import locate
from PIL import Image
m=model_for_trials()
c=ex.Cameras(m)
print(m.neq,m.eq_data)
for condition,kind,z in [('jaw','held_low',26),('jaw','held_low',27),('adhesion','parked_low',27),('park','parked_low',27),('clear','none',27)]:
 r=dict(ex.protocol()[4],condition=condition,kind=kind,z=z,gap=1.1)
 e=prepare(m,r)
 for i in range(2):
    mj.mj_forward(m,e.data)
    print(condition,z,i,round(observed_z(e),4),round(e.data.body('block').xpos[2],5),score(e)['success'],locate(Image.fromarray(c.render(e.data,'side')),'side'))
    if not i:lift(e)
