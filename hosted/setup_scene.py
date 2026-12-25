"""Stage 1: build the scene on Cyberwave. Starts no simulation and moves no robot.

  ../.venv-cyberwave/bin/python setup_scene.py look      # reads only: what this key can see
  ../.venv-cyberwave/bin/python setup_scene.py create    # makes one new environment and downloads it

Needs CYBERWAVE_API_KEY in this terminal, limited to one new workspace, and the two files in upload/ added to that workspace.
Refuses to touch an environment that already exists. IDs go to private files, never to the screen. The key is never read or saved here.
"""
import argparse
import hashlib
import json
import os
import time
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from link import plain

HERE = Path(__file__).resolve().parent
SDK, NAME = '0.7.6', 'Prove the Drop'
SPACE = ('Prove the Drop Sim', 'your-workspace')   # name, web address
UPLOADS = dict(block='proof-block', tray='proof-tray')
CATALOG = dict(arm='the-robot-studio/so101', camera='cyberwave/standard-cam')
ITEMS = dict(arm='so101_robot', block='proof_block', tray='proof_tray', desk='desk_camera', side='side_camera')
OVERRIDES = ('BASE_URL', 'ENVIRONMENT', 'ENVIRONMENT_ID', 'WORKSPACE_ID', 'SOURCE_TYPE', 'MQTT_HOST', 'MQTT_TOPIC_PREFIX', 'SDK_AUTO_ATTACH_CONTROLLER')


class Refused(RuntimeError):
    """Nothing further is done."""


# ---- rotations: Cyberwave quaternions are x, y, z, w ----
def matrix(q):
    x, y, z, w = np.asarray(q, float)/np.linalg.norm(q)
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])


def quaternion(R):
    K = np.array([[R[0, 0]-R[1, 1]-R[2, 2], 0, 0, 0], [R[0, 1]+R[1, 0], R[1, 1]-R[0, 0]-R[2, 2], 0, 0],
                  [R[0, 2]+R[2, 0], R[1, 2]+R[2, 1], R[2, 2]-R[0, 0]-R[1, 1], 0], [R[2, 1]-R[1, 2], R[0, 2]-R[2, 0], R[1, 0]-R[0, 1], np.trace(R)]])
    q = np.linalg.eigh(K)[1][:, -1]
    return [float(v) for v in (q if q[3] >= 0 else -q)]


def camera_pose(want, sensor):
    """Where the camera body goes so that its lens (x right, y up, looking along -z) lands on `want`."""
    offset = sensor.get('offset') or sensor.get('pose') or {}
    p, q = offset.get('position') or {}, offset.get('rotation') or offset.get('orientation') or dict(w=1)
    lens = matrix([q.get(k, 0) for k in 'xyzw'])
    R = np.column_stack([want['right'], want['up'], -np.array(want['forward'])])@lens.T
    return [float(v) for v in np.array(want['position_m'])-R@[p.get(k, 0) for k in 'xyz']], quaternion(R)


def view_settings(sensor, want):
    """Picture size and vertical view angle, in whichever fields this camera already uses."""
    have = sensor.get('parameters') or {}
    angles = dict(vfov_rad=float(np.radians(want['fovy_deg'])), fovy=want['fovy_deg'], fov_degrees=want['fovy_deg'])
    used = [k for k in angles if k in have or k in sensor] or ['fovy', 'fov_degrees']
    patch = dict(parameters=dict(width=want['width'], height=want['height'], **{k: angles[k] for k in used if k in have or k not in sensor}))
    patch.update({k: angles[k] for k in used if k in sensor})
    return patch


# ---- reading ----
def one(items, what):
    items = list(items)
    if len(items) != 1:
        raise Refused(f'expected exactly one {what}, found {len(items)}')
    return items[0]


def look(cw):
    c = cw.config
    if c.runtime_mode != 'simulation' or c.source_type not in ('sim', 'sim_tele'):
        raise Refused('not in simulation mode')
    # The real list holds every workspace the owner belongs to, whatever the key is limited to. So pick ours by name, and name it while reading what is in it.
    space = one((w for w in cw.workspaces.list() if (w.name, w.slug) == SPACE), f'workspace called "{SPACE[0]}"')
    c.workspace_id = str(space.uuid)
    projects = [p for p in cw.projects.list() if p.workspace_uuid == space.uuid]
    taken = [e.name for p in projects for e in cw.environments.list(project_id=p.uuid)]
    mine = [cw.assets.get(str(a.uuid)) for a in cw.assets.list() if a.name in UPLOADS.values()]
    mine = [a for a in mine if a.workspace_uuid in (None, space.uuid)]
    assets = {k: one((a for a in mine if a.name == n), f'uploaded item called {n}') for k, n in UPLOADS.items()}
    for a in assets.values():
        if a.visibility != 'private':
            raise Refused(f'{a.name} is {a.visibility}. Set it to Private first')
    c.workspace_id = None   # naming a workspace hides the public catalog
    for k, key in CATALOG.items():
        assets[k] = cw.assets.get_by_registry_id(key)
        if assets[k] is None:
            raise Refused(f'{key} is not in the catalog')
    for a in assets.values():
        if a.supported_simulation_backends and 'mujoco' not in a.supported_simulation_backends:
            raise Refused(f'{a.name} is not marked for MuJoCo')
    return space, projects, taken, assets


# ---- building ----
def create(cw, scene, folder, target_file, say=print):
    if target_file.exists():
        raise Refused(f'{target_file.name} already exists. A scene was already built')
    space, projects, taken, assets = look(cw)
    if NAME in taken:
        raise Refused(f'an environment called "{NAME}" already exists. This script never changes existing ones')
    folder.mkdir(mode=0o700, parents=True)
    project = next((p for p in projects if p.name == NAME), None) or cw.projects.create(name=NAME, workspace_id=space.uuid)
    if str(cw.projects.get(str(project.uuid)).workspace_uuid) != str(space.uuid):
        raise Refused('the new folder landed in another workspace. Nothing was put in it')
    env = str(cw.environments.create(name=NAME, project_id=project.uuid, description='Simulation only.').uuid)
    _save(folder/'environment.json', dict(environment_id=env))
    say('made a new empty environment')

    def add(key, asset, position, rotation=(0, 0, 0, 1), fixed=True):
        twin = cw.twin(asset_key=str(asset.uuid), environment_id=env, name=ITEMS[key], fixed_base=fixed,
                       **dict(zip(('position_x', 'position_y', 'position_z'), map(float, position))),
                       **dict(zip(('rotation_x', 'rotation_y', 'rotation_z', 'rotation_w'), map(float, rotation))))
        ids[key] = str(twin.uuid); _save(folder/'environment.json', dict(environment_id=env, **ids))
        return twin

    ids, yaw = {}, scene['arm']['yaw_rad']
    arm = add('arm', assets['arm'], scene['arm']['position_m'], (0, 0, np.sin(yaw/2), np.cos(yaw/2)))
    for key in ('block', 'tray'):
        add(key, assets[key], scene[key]['position_m'], fixed=scene[key]['fixed'])
    say('placed the robot, block and tray')
    for key in ('desk', 'side'):
        want = scene['cameras'][key]
        twin = add(key, assets['camera'], want['position_m'])
        sensor = one((s for s in twin.get_schema().get('sensors') or [] if str(s.get('type')).lower() in ('rgb', 'camera')), f'picture sensor on the {key} camera')
        p, q = camera_pose(want, sensor)
        cw.twins.update_state(ids[key], dict(zip(('position_x', 'position_y', 'position_z', 'rotation_x', 'rotation_y', 'rotation_z', 'rotation_w'), p+q)))
        cw.twins.update_sensor(ids[key], sensor['name'], view_settings(sensor, want))
    say('placed and aimed both cameras')
    # Joint commands need a teleop controller. Attach it now, or the SDK changes the scene at the first command of a paid run.
    arm._ensure_controller_ready()
    listed = {str(t.uuid): t.name for t in cw.twins.list(environment_id=env)}
    if listed != {ids[k]: ITEMS[k] for k in ITEMS}:
        raise Refused(f'expected five items, the environment has {sorted(listed.values())}')
    if cw.environments.simulations.list(env):
        raise Refused('A SIMULATION IS RUNNING in the new environment. Stop it in the browser now')
    digest = export(cw, env, folder)
    _save(target_file, dict(environment_id=env, **{k: ids[k] for k in ('arm', 'block', 'desk', 'side')}))
    say(f'downloaded the scene, SHA-256 {digest}')
    say('no simulation was started')


def export(cw, env, folder):
    out = folder/'scene.zip'
    if out.exists():
        raise Refused(f'{out.name} already exists')
    cw.environments.export_mujoco_scene(env, str(out))
    with ZipFile(out) as z:
        if 'mujoco_scene.xml' not in z.namelist():
            raise Refused('the download has no mujoco_scene.xml')
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    _save(folder/'export.json', dict(origin='Cyberwave SDK export', sdk=SDK, sha256=digest))
    return digest


def _save(path, data):
    part = path.with_suffix('.part')
    part.write_text(json.dumps(data, indent=1)+'\n'); part.chmod(0o600); part.replace(path)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('action', choices=['look', 'create'])
    action, cw = p.parse_args().action, None
    try:
        if not os.getenv('CYBERWAVE_API_KEY'):
            raise Refused('set CYBERWAVE_API_KEY in this terminal. Do not paste it into chat')
        odd = [f'CYBERWAVE_{k}' for k in OVERRIDES if os.getenv(f'CYBERWAVE_{k}')]
        if odd:
            raise Refused(f'unset {", ".join(odd)} first')
        import cyberwave
        if cyberwave.__version__ != SDK:
            raise Refused(f'cyberwave {cyberwave.__version__} is installed, this was written for {SDK}')
        cw = cyberwave.Cyberwave(mode='simulation')
        if action == 'look':
            _, _, taken, _ = look(cw)
            print(f'Ready. Right workspace, both uploads found and private, robot and camera in the catalog. "{NAME}" is {"TAKEN" if NAME in taken else "free"}.')
        else:
            folder = HERE/'setup'/time.strftime('%Y%m%dT%H%M%S')
            create(cw, json.loads((HERE/'scene.json').read_text()), folder, HERE/'target.json')
            print(f'Next: ../.venv/bin/python check_export.py setup/{folder.name}/scene.zip')
    except Refused as exc:
        raise SystemExit(f'Stopped: {exc}')
    except Exception as exc:
        raise SystemExit(f'Stopped: {type(exc).__name__}: {plain(exc)}\nIf an environment called "{NAME}" was made, delete it in the browser before trying again.')
    finally:
        if cw is not None:
            cw.disconnect()


if __name__ == '__main__':
    main()
