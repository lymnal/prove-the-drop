"""SO-101 local simulation dispatcher. Gate on measured arm pose before issuing an open."""
from separation import separate
from pick_place import JOINTS,GRASP_POINT,solve_pose
from recovery import CENTERS
import numpy as np
import mujoco as mj

def inspect_release(e,first,target,open_once,observe):
    if first['decision']!='done':return 'review'
    kin=mj.MjData(e.model)
    for j in JOINTS:kin.joint(j).qpos[:]=e.data.joint(j).qpos
    mj.mj_forward(e.model,kin)
    g=kin.body('gripper')
    xyz=g.xpos+g.xmat.reshape(3,3)@GRASP_POINT
    distance=np.linalg.norm(xyz[:2]-CENTERS[target])
    if distance>.075 and xyz[2]>.060:
        e.settle(.75)
        second=observe(2)
        return 'done' if second['decision']=='done' and 0<second['time']-first['time']<=1.25 else 'review'
    if not (distance<=.025 and .015<=xyz[2]<=.045):return 'review'
    p=e._tool_point().copy()
    try:
        seed=solve_pose(e.model,kin,p,e.prev[:-1])
        seed=solve_pose(e.model,kin,p+[0.,0.,.03],seed)
        solve_pose(e.model,kin,p,seed)
    except RuntimeError:return 'review'
    return separate(e,open_once,observe)
