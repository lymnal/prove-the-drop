"""Trusted offline scene ingress. No network, credentials or connection to hardware."""
import json, hashlib, shutil
from pathlib import Path
from uuid import UUID
import run_twin as rt
from release_lab import trial
import experiment as ex

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load_scene(out, archive=None, twin=None):
    if bool(archive)!=bool(twin):
        raise ValueError('Provide both --zip and --twin or neither')
    ex.validate()
    scene=Path(ex.SORT_SCENE)
    origin={'source':'local reference','cloud_execution':False,'authenticated_origin':False}
    if archive:
        prefix=str(UUID(twin))
        folder=out/'input'
        folder.mkdir()
        shutil.copyfile(archive,folder/'scene.zip')
        sha=digest(archive)
        ex.dump(folder/'export.json',dict(arm_id=prefix,sha256=sha))
        _,ns=rt.unpack(folder,out/'extracted')
        scene=rt.compose(out/'extracted'/'mujoco_scene.xml',ns)
        origin.update(source='user-provided archive with local desk and task',archive_sha256=sha)
    model=ex.mj.MjModel.from_xml_path(str(scene))
    rt.check(model)
    cam=ex.Cameras(model)
    for i, expected in ((5,['miss','done']),(17,['done'])):
        row=trial(ex.protocol()[i-1],model,cam,out)
        ex.dump(out/f'control_{i}.json',row)
        if ([s['result']['decision'] for s in row['steps']]!=expected or
            [s['truth']['success'] for s in row['steps']]!=[d=='done' for d in expected]):
            raise ValueError('Control mismatch. Inspect calibration, kinematics and contact logs.')
    origin.update(scene_sha256=digest(scene),controls_passed=[5,17],
                  engine='local MuJoCo '+ex.mj.__version__,frame_class=ex.CapturedVideoFrame.__module__)
    ex.dump(out/'origin.json',origin)
    return model,cam
