"""Local simulation only. Use a trusted, arm-only Cyberwave export at the origin."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
from uuid import UUID
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import experiment as exp
from playground import NAMES

ROOT = Path(__file__).resolve().parent

def unpack(folder, destination):
    info = json.loads((folder / "export.json").read_text())
    prefix = UUID(info["arm_id"]).hex + "__"
    z = folder / "scene.zip"
    if hashlib.sha256(z.read_bytes()).hexdigest() != info["sha256"]:
        raise ValueError("Export changed")
    destination.mkdir()
    with ZipFile(z) as pack:
        if len(pack.infolist()) > 4096 or sum(f.file_size for f in pack.infolist()) > 512*1024**2:
            raise ValueError("Unexpectedly large scene")
        for member in pack.infolist():
            name = member.filename
            if "\\" in name or ".." in PurePosixPath(name).parts or name.startswith("/"):
                raise ValueError("Invalid scene path")
            if member.is_dir():
                continue
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as out:
                out.write(pack.read(member))
    return info, prefix

def compose(xml, prefix):
    scene = ET.parse(xml).getroot()
    if scene.tag != "mujoco" or any(scene.find(".//"+tag) is not None
            for tag in ("include","plugin","keyframe","attach","replicate")):
        raise ValueError("Expected flat arm-only MJCF without plugins, includes or keyframes")
    for element in scene.iter():
        for key in ("file","meshdir","texturedir","assetdir"):
            value = element.get(key,"")
            if value.startswith("/") or ".." in PurePosixPath(value).parts or "\\" in value:
                raise ValueError("Nonlocal asset path")
    world = scene.find("worldbody")
    if world is None:
        raise ValueError("Missing worldbody")
    joints = list(world.iter("joint"))
    if len(joints) != 6 or {n.get("name") for n in joints} != {prefix+n for n in NAMES}:
        raise ValueError("Expected six joints on the selected SO-101. Found " +
                         repr([j.get("name") for j in joints]))
    # Strip only this arm's namespace, including all references.
    for node in scene.iter():
        for key, value in list(node.attrib.items()):
            if value.startswith(prefix):
                node.set(key, value[len(prefix):])
    actuators = scene.find("actuator")
    if actuators is None or len(actuators)!=6 or {a.get("joint") for a in actuators} != set(NAMES):
        raise ValueError("Expected six joint actuators")
    for actuator in actuators:
        if actuator.tag != "position":
            raise ValueError("Check the control law before adapting non-position actuators")
        actuator.set("name",actuator.get("joint"))
    if not any(b.get("name")=="gripper" for b in world.iter("body")):
        raise ValueError("Check gripper frame and tool offset")
    # The task objects and both camera poses are local. The exported arm is retained.
    for name in ("desk.xml","sort.xml"):
        for obj in ET.parse(ROOT/"model"/name).getroot().find("worldbody"):
            if obj.tag != "light":
                world.append(obj)
    output = xml.with_name("proof_scene.xml")
    with output.open("xb") as f:
        ET.ElementTree(scene).write(f,encoding="utf-8")
    return output

def check(model):
    import numpy as np
    reference = exp.mj.MjModel.from_xml_path(str(exp.SORT_SCENE))
    if model.nq != reference.nq or model.nv != reference.nv or model.nu != 6:
        raise ValueError("Unexpected degrees of freedom")
    for n in NAMES:
        if not np.allclose(model.actuator(n).ctrlrange,reference.actuator(n).ctrlrange,atol=.01):
            raise ValueError("Different control limits for "+n)
        a, b = model.joint(n), reference.joint(n)
        if not np.allclose(a.axis,b.axis,atol=.001) or not np.allclose(a.range,b.range,atol=.01):
            raise ValueError("Joint axis or range mismatch at "+n)
    # Match the Cartesian convention used by solve_pose at two known joint poses.
    for pose in ((0,0,0,0,0,.3),(.25,-.8,.45,1.3,.2,.55)):
        poses=[]
        for m in (reference,model):
            d=exp.mj.MjData(m)
            for name,angle in zip(NAMES,pose):
                d.joint(name).qpos[0]=angle
            exp.mj.mj_forward(m,d)
            body=d.body("gripper")
            poses.append((body.xpos.copy(),body.xmat.copy()))
        if any(not np.allclose(x,y,atol=.002) for x,y in zip(*poses)):
            raise ValueError("Gripper frame changed. Recheck inverse kinematics.")
    if not .0001 <= model.opt.timestep <= .01:
        raise ValueError("Check physics time step")

def run(folder, output):
    exp.validate()
    output.mkdir(exist_ok=False, parents=True)
    if folder:
        info,prefix=unpack(folder,output/"arm")
        scene=compose(output/"arm"/"mujoco_scene.xml",prefix)
    else:
        scene=exp.SORT_SCENE
        info={"origin":"local SO-101 baseline"}
    model=exp.mj.MjModel.from_xml_path(str(scene))
    check(model)
    cam=exp.Cameras(model)
    rgb=output/"rgb"
    rgb.mkdir()
    results=[]
    for i in (5,17):
        row=exp.episode(exp.protocol()[i-1],model,cam,rgb)
        results.append(row)
        exp.dump(output/f"trial_{i}.json",row)
        print(i,row["observation"]["decision"],row["final"],row["after"]["success"])
    a,b=results
    def outcome(r, fault):
        obs=r["observation"]
        return (r["returns"]==["OK"]*5 and obs["desk_only"]=="done"
            and r["initial"]["success"]==r["before"]["success"]== (not fault)
            and obs["decision"]==("miss" if fault else "done")
            and bool(r["recheck"])==fault and r["final"]=="done"
            and r["after"]["success"] and r["after"]["contact"])
    passed=outcome(a,True) and outcome(b,False)
    exp.dump(output/"report.json",dict(source=info,execution="local MuJoCo, CPU RGB",
        cloud_run=False,scene_xml_sha256=hashlib.sha256(scene.read_bytes()).hexdigest(),
        pair_reproduced=passed,metrics=exp.summary(results)))
    if not passed:
        raise SystemExit("Mismatch. Review RGB, calibration and physics before continuing.")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument("--baseline",action="store_true")
    group.add_argument("--export",type=Path)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    run(args.export,args.out)
