"""Cyberwave's public LeRobot SO101 URDF as a separate local MuJoCo backend."""
import hashlib, json, tempfile, copy
from pathlib import Path
from xml.etree import ElementTree as ET
import numpy as np
import mujoco as mj
import camera, recovery
from pick_place import JOINTS
from station import side_b,SHIFT
ROOT=Path(__file__).resolve().parent
ARM=ROOT/'model/CybModSO101.urdf'
PIN=json.loads((ROOT/'catalog_sources.json').read_text())
NAMES=(*JOINTS,'gripper')
def verify():
    for f,h in [(ARM,PIN['urdf']),*((ROOT/'model/assets'/name,h) for name,h in PIN['meshes'].items())]:
        if hashlib.sha256(f.read_bytes()).hexdigest()!=h:raise ValueError(f'Unverified file {f.name}')
def fmt(q):return ' '.join(format(x,'.15g') for x in q)
def source():
    verify()
    tree=ET.parse(ARM)
    meshes={Path(x.get('filename')).name for x in tree.iter('mesh')}
    assert meshes==set(PIN['meshes'])
    ET.SubElement(ET.SubElement(tree.getroot(),'mujoco'),'compiler',discardvisual='false',fusestatic='false',meshdir='assets')
    with tempfile.TemporaryDirectory(dir=ROOT/'model') as d:
        u=Path(d)/'arm.urdf'
        tree.find('mujoco/compiler').set('meshdir',str(ROOT/'model/assets')+'/')
        tree.write(u)
        raw=mj.MjModel.from_xml_path(str(u))
        assert raw.nq==6 and raw.nu==0
        p=Path(d)/'out.xml'
        mj.mj_saveLastXML(str(p),raw)
        out=ET.parse(p)
    out.find('compiler').set('meshdir','assets')
    return raw,out
def place(arm,ref,root):
    def transform(model):
        d=mj.MjData(model);mj.mj_forward(model,d)
        return d.body('shoulder').xmat.reshape(3,3).copy(),d.body('shoulder').xpos.copy()
    r0,t0=transform(arm);r1,t1=transform(ref)
    R=r1@r0.T;t=t1-R@t0
    q=np.zeros(4);mj.mju_mat2Quat(q,np.ascontiguousarray(R.ravel()))
    root.find('./worldbody/body').attrib.update(pos=fmt(t),quat=fmt(q))
    return R,t
def model(profile='native'):
    raw,tree=source()
    root=tree.getroot()
    ref=mj.MjModel.from_xml_path(str(ROOT/'model/so101.xml'))
    R,t=place(raw,ref,root)
    src=ET.parse(ROOT/'model/so101.xml')
    root.append(src.find('option'))
    world=root.find('worldbody')
    actuator=ET.SubElement(root,'actuator')
    for i,name in enumerate(NAMES,1):
        el=world.find(".//joint[@name='%d']"%i)
        el.attrib.update(name=name,damping='.60',frictionloss='.052',armature='.028')
        ET.SubElement(actuator,'position',name=name,joint=name,kp='998.22',kv='2.731',forcerange='-2.94 2.94',ctrlrange=el.get('range'))
    for geom in world.iter('geom'):
        geom.set('group','2' if geom.get('group')=='1' else '3')
    if profile in ('pads','mount'):
        ET.SubElement(ET.SubElement(root,'contact'),'exclude',body1='base',body2='shoulder')
    if profile=='pads':
        # MuJoCo convexifies mesh collisions. Use the benchmark's decomposed finger
        # contacts instead, retaining all catalog visuals, kinematics and inertias.
        for name in ('collision_gripper','collision_gripper_mesh'):
            defs=src.find(".//default[@class='"+name+"']")
            if root.find('default') is None: ET.SubElement(root,'default')
            root.find('default').append(copy.deepcopy(defs))
        for mesh in src.findall('asset/mesh'):
            if 'gripper_part' in mesh.get('file',''):root.find('asset').append(copy.deepcopy(mesh))
        for name,other in [('gripper','gripper'),('jaw','moving_jaw_so101_v1')]:
            link=world.find(".//body[@name='"+name+"']")
            for geom in link.findall('geom'):
                if geom.get('group')=='3' and geom.get('mesh') in ('wrist_roll_follower_so101_v1','moving_jaw_so101_v1'):
                    link.remove(geom)
            for geom in src.find(".//body[@name='"+other+"']").findall('geom'):
                if geom.get('class','').startswith('collision_gripper'):link.append(copy.deepcopy(geom))
    else:assert profile in ('mount','native')
    for f in ['desk','sort']:
        for obj in ET.parse(ROOT/('model/'+f+'.xml')).find('worldbody'):world.append(obj)
    for n in ('red_tray','tray','desk_view'):
        b=world.find("./*[@name='"+n+"']")
        p=list(map(float,b.get('pos').split()))
        b.set('pos',fmt([p[0]+SHIFT[0],p[1]+SHIFT[1],p[2]]))
    world.find(".//geom[@name='block_geom']").attrib.update(size=".014 .016 .015",mass=".028",friction=".68 .005 .0001")
    for n in ('tray','red_tray'):world.find("./body[@name='"+n+"']/geom").set("friction","0.72 0.005 0.0001")
    eq=ET.SubElement(root,'equality')
    ET.SubElement(eq,'weld',name='test_bond',body1='gripper',body2='block',active='false',solref='0.01 1',solimp='.90 .95 .001')
    with tempfile.NamedTemporaryFile(suffix='.xml',dir=ROOT/'model') as f:
        tree.write(f,encoding='utf-8');f.flush()
        m=mj.MjModel.from_xml_path(f.name)
    camera.sidecam=side_b
    recovery.CENTERS.update(red_tray=(.204,-.095),green_tray=(.204,.135))
    assert m.nu==6 and all(np.allclose(m.joint(n).range,raw.joint(str(i+1)).range) for i,n in enumerate(NAMES))
    return m
