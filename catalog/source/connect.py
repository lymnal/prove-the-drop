"""Cyberwave project setup and MuJoCo export. No simulation start or hardware commands."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from uuid import UUID
from zipfile import ZipFile

ARM = "the-robot-studio/so101"
NAME = "Proof of Done"

def uid(x):
    return str(UUID(str(x)))

def only(items, name):
    matches = [x for x in items if x.name == name]
    if len(matches) > 1:
        raise ValueError("Ambiguous " + name + ". Use explicit environment and arm IDs.")
    return matches[0] if matches else None

def setup(cw, project, folder):
    project = uid(project)
    # Refuse to adopt or modify any existing environment, even one with the same name.
    if only(cw.environments.list(project_id=project), NAME):
        raise ValueError("Existing environment. Use export with its environment and arm IDs.")
    env = cw.environments.create(name=NAME, project_id=project,
                                 description="Simulation only. Proof of Done SO-101 export.")
    eid = uid(env.uuid)
    (folder / "environment.txt").write_text(eid)
    arm = cw.get_scene(eid).add_twin(asset_key=ARM, name="so101_robot",
                                     position=[0,0,0], fixed_base=True)
    return eid, uid(arm.uuid)

def download(cw, env, arm, folder):
    eid, tid = uid(env), uid(arm)
    out = folder / "scene.zip"
    if out.exists():
        raise FileExistsError(out)
    info = dict(environment_id=eid, arm_id=tid, origin="SDK export requested")
    metadata = folder / "export.json"
    metadata.write_text(json.dumps(info, indent=2))
    cw.environments.export_mujoco_scene(eid, str(out))
    with ZipFile(out) as scene:
        if "mujoco_scene.xml" not in scene.namelist():
            raise ValueError("Expected mujoco_scene.xml at the root of the export")
    info.update(origin="Cyberwave SDK export", sha256=hashlib.sha256(out.read_bytes()).hexdigest())
    metadata.write_text(json.dumps(info, indent=2))
    print("Downloaded scene. No simulation started. SHA256", info["sha256"])

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("list")
    for action in ("create","export"):
        s = sub.add_parser(action)
        s.add_argument("folder", type=Path)
        if action == "create":
            s.add_argument("--project", type=uid, required=True)
        else:
            s.add_argument("--environment", type=uid, required=True)
            s.add_argument("--arm", type=uid, required=True)
    args = p.parse_args()
    if not os.getenv("CYBERWAVE_API_KEY"):
        p.error("Configure CYBERWAVE_API_KEY in your local environment. Do not paste it into chat.")
    from cyberwave import Cyberwave
    cw = Cyberwave()
    try:
        if args.action == "list":
            for w in cw.workspaces.list():
                for project in cw.projects.list(workspace_id=w.uuid):
                    print(w.name, "/", project.name, uid(project.uuid))
            return
        args.folder.mkdir(mode=0o700, parents=True, exist_ok=False)
        pair = setup(cw, args.project, args.folder) if args.action=="create" else (args.environment,args.arm)
        download(cw, *pair, args.folder)
    finally:
        cw.disconnect()

if __name__ == "__main__":
    main()
