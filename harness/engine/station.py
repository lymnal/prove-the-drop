"""SO-101 station B and read-only Cyberwave export loader. Offline MuJoCo only."""
from pathlib import Path
from xml.etree import ElementTree as ET
import tempfile
import camera, recovery
import fixture as F
from fixture import mj,ex
import run_twin
BASE=Path(__file__).resolve().parent
SHIFT=(-.016,.020)
original_side=camera.sidecam
def side_b(elev=9):
    v,f=original_side(elev)
    v=v.copy()
    v[9:11]+=SHIFT
    return v,f
def assemble(arm=None,folder=None):
    """Build a flat station with either the reference arm or a checked offline export."""
    if arm:
        info,prefix=run_twin.unpack(Path(arm),folder/'extracted')
        path=run_twin.compose(folder/'extracted'/'mujoco_scene.xml',prefix)
        run_twin.check(mj.MjModel.from_xml_path(str(path)))
    else:
        path=BASE/'model/so101.xml'
    tree=ET.parse(path)
    root=tree.getroot()
    world=root.find('worldbody')
    if not arm:
        for f in ['desk','sort']:
            for obj in ET.parse(BASE/('model/'+f+'.xml')).find('worldbody'):
                world.append(obj)
    for n in ('red_tray','tray','desk_view'):
        b=world.find("./*[@name='"+n+"']")
        p=list(map(float,b.get('pos').split()))
        b.set('pos',f'{p[0]+SHIFT[0]:.6f} {p[1]+SHIFT[1]:.6f} {p[2]}')
    block=world.find(".//geom[@name='block_geom']")
    block.attrib.update(size=".014 .016 .015",mass=".028",friction=".68 .005 .0001")
    for tray in ('tray','red_tray'):
        world.find("./body[@name='"+tray+"']/geom").set("friction","0.72 0.005 0.0001")
    eq=root.find('equality')
    if eq is not None and len(eq):raise ValueError('An arm without existing constraints is required')
    if eq is None:eq=ET.SubElement(root,'equality')
    ET.SubElement(eq,'weld',name='test_bond',body1='gripper',body2='block',active='false',solref='0.01 1',solimp='.90 .95 .001')
    with tempfile.NamedTemporaryFile(suffix='.xml',dir=path.parent) as f:
        tree.write(f,encoding='utf-8')
        f.flush()
        m=mj.MjModel.from_xml_path(f.name)
    run_twin.check(m)
    if abs(m.opt.timestep-.005)>1e-9:raise ValueError('Expected 5 ms integration steps')
    camera.sidecam=side_b
    recovery.CENTERS.update(red_tray=(.204,-.095),green_tray=(.204,.135))
    return m
