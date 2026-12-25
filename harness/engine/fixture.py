"""Controlled local SO-101 disturbances. No network or hardware."""
import copy
import numpy as np
import experiment as ex
from experiment import mj
import hard_failures as hf
from pathlib import Path
from pick_place import GRASP_POINT, JOINTS, OPEN
from score_release import score

def model_for_trials():
    path=Path('model/sort.xml')
    # Compile a disabled synthetic attachment to the fixed gripper, only enabled in adhesion scenarios.
    xml=path.read_text().replace('</mujoco>', '''<equality><weld name="tether" body1="gripper" body2="block" active="false" solref="0.010 1" solimp="0.99 0.999 0.001"/></equality></mujoco>''')
    import tempfile
    with tempfile.NamedTemporaryFile(mode='w',suffix='.xml',dir=path.parent) as f:
        f.write(xml)
        f.flush()
        return mj.MjModel.from_xml_path(f.name)

def attach(e,clearance):
    m,d=e.model,e.data
    mj.mj_forward(m,d)
    b=d.body('block')
    g=d.body('gripper')
    R=g.xmat.reshape(3,3).T
    a=m.eq_data[0]
    a[:3]=0
    a[3:6]=R@(b.xpos-g.xpos+[0,0,clearance])
    mj.mju_mat2Quat(a[6:10],(R@b.xmat.reshape(3,3)).ravel())
    d.eq_active[0]=1
    e.settle(.4)

def clone(e):
    f=copy.copy(e)
    f.data=copy.copy(e.data)
    f.kin=copy.copy(e.kin)
    f.xy=e.xy.copy()
    f.prev=e.prev.copy()
    return f

def prepare(m,r):
    hf.LOW_Z=r['z']/1000
    e=ex.setup(m,r)
    ex.perform(e)
    if r['condition']=='adhesion':attach(e,r['gap']/1000)
    return e

def observed_z(e):
    # Forward kinematics from five measured arm joints, excluding the jaw.
    kin=mj.MjData(e.model)
    for n in JOINTS:kin.joint(n).qpos[:]=e.data.joint(n).qpos
    mj.mj_forward(e.model,kin)
    g=kin.body('gripper')
    return float((g.xpos+g.xmat.reshape(3,3)@GRASP_POINT)[2])

def lift(e):
    p=e._tool_point().copy()
    p[2]+=.015
    e._go(p,e.prev[-1],.50)
    e.settle(.25)
def reopen(e,persistent):
    if not persistent:e.data.eq_active[0]=0
    # A persistent stuck jaw ignores the open command. A persistent bond stays attached.
    actual=e.prev[-1] if persistent else OPEN
    e._go(e._tool_point(),actual,.65)
    e._go([*e.xy,ex.HOVER],actual,.75)
    e._go(ex.HOME,actual,1.)
    e.settle(1.5)
