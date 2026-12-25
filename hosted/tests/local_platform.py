"""A tiny imitation of the Cyberwave web API on this computer, so the real SDK can be exercised without an account.

Response fields follow the SDK's own data models. It cannot show how the real service behaves.
"""
import io
import json
import re
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import kin
from setup_scene import NAME, SPACE, matrix, quaternion

DAY = '2001-01-01T00:00:00Z'
LENS = dict(name='color_camera', type='rgb', parent_link='generic_camera_link', parameters=dict(width=1280, height=720, update_rate=30.0, vfov_rad=1.0248573367710703),
            offset=dict(position=dict(x=.034, y=0.0, z=.018), rotation=dict(w=-.5, x=-.5, y=.5, z=.5)))   # copied from the SDK's bundled catalog

REAL_LENS = dict({k: v for k, v in LENS.items() if k != 'offset'}, type='camera', pose=dict(position=LENS['offset']['position'], orientation=LENS['offset']['rotation']))   # the public catalog's shape on 2026-12-23


class Platform:
    def __init__(self, workspaces=1, visibility='private', environment=None, uploads=('proof-block', 'proof-tray'), ours=SPACE, misplace=False, lens=REAL_LENS):
        new = lambda: str(uuid.uuid4())
        self.calls, self.unknown, self.twins, self.running, self.named, self.misplace, self.lens = [], [], {}, [], [], misplace, lens
        self.spaces = [dict(uuid=new(), name=ours[0] if i == 0 else f'space {i}', description='', organization='o', slug=ours[1] if i == 0 else f's{i}', users=[], owner=None, created_at=DAY, updated_at=DAY, metadata={}) for i in range(workspaces)]
        self.projects = [self.project('Default Folder')]+[self.project(NAME, s['uuid']) for s in self.spaces[1:]]   # a namesake elsewhere must be left alone
        self.environments = [self.environment(environment, self.projects[0]['uuid'])] if environment else []
        self.environments += [self.environment(NAME, p['uuid']) for p in self.projects[1:]]
        asset = lambda name, key=None, vis='public', space=None: dict(uuid=new(), name=name, description='', created_at=DAY, updated_at=DAY, visibility=vis, registry_id=key, workspace_uuid=space, supported_simulation_backends=['mujoco'])
        self.assets = [asset('SO-101', 'the-robot-studio/so101'), asset('Standard Camera', 'cyberwave/standard-cam')]+[asset(n, None, visibility, self.spaces[0]['uuid']) for n in uploads]
        self.policy = dict(uuid=new(), name='Keyboard', description='', controller_type='teleop', metadata=dict(input_device='keyboard'), visibility='public', created_at=DAY, updated_at=DAY)
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def answer(self):
                url = urlparse(self.path); size = int(self.headers.get('Content-Length') or 0)
                body = json.loads(self.rfile.read(size)) if size else None
                outer.calls.append((self.command, url.path, body))
                outer.named.append((url.path, parse_qs(url.query).get('workspace_uuid')))
                code, data = outer.route(self.command, url.path, parse_qs(url.query), body)
                raw = data if isinstance(data, bytes) else json.dumps(data).encode()
                self.send_response(code); self.send_header('Content-Type', 'application/zip' if isinstance(data, bytes) else 'application/json')
                self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)
            do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = answer

            def log_message(self, *_):
                pass
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler); self.url = f'http://127.0.0.1:{self.server.server_port}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown(); self.server.server_close()

    def project(self, name, space=None):
        return dict(uuid=str(uuid.uuid4()), name=name, description='', workspace_uuid=space or self.spaces[0]['uuid'], organization_uuid='o', owner_uuid='u', visibility='private', created_at=DAY, updated_at=DAY)

    def environment(self, name, project):
        return dict(uuid=str(uuid.uuid4()), name=name, description='', project_uuid=project, created_at=DAY, updated_at=DAY, control_plane_access='write')

    def route(self, method, path, query, body):
        parts = path.removeprefix('/api/v1/').strip('/').split('/')
        match (method, *parts):
            case ('GET', *_, 'workspaces'): return 200, self.spaces
            case ('GET', 'projects'): return 200, self.projects
            case ('POST', 'projects'): self.projects.append(self.project(body['name'], self.spaces[-1]['uuid'] if self.misplace else body['workspace_uuid'])); return 200, self.projects[-1]
            case ('GET', 'projects', p): return 200, next(x for x in self.projects if x['uuid'] == p)
            case ('GET', 'projects', p, 'environments'): return 200, [e for e in self.environments if e['project_uuid'] == p]
            case ('POST', 'projects', p, 'environments'): self.environments.append(self.environment(body['name'], p)); return 200, self.environments[-1]
            case ('GET', 'environments', e): return 200, next(x for x in self.environments if x['uuid'] == e)
            case ('GET', 'environments', e, 'twins'): return 200, [t for t in self.twins.values() if t['environment_uuid'] == e]
            case ('GET', 'environments', _, 'simulations'): return 200, dict(active_simulations=self.running)
            case ('GET', 'environments', _, 'mujoco-scene'): return 200, dict(status='ready', url='/media/scene.zip')
            case ('GET', 'media', 'scene.zip') | ('GET', '', 'media', 'scene.zip'): return 200, self.zip()
            case ('GET', 'assets'): return 200, [a for a in self.assets if a['registry_id'] == query.get('registry_id', [a['registry_id']])[0] and a['workspace_uuid'] == query.get('workspace_uuid', [a['workspace_uuid']])[0]]   # naming a workspace hides the public catalog, as the real service does
            case ('GET', 'assets', a): return 200, next(x for x in self.assets if x['uuid'] == a)
            case ('GET', 'controller-policies'): return 200, [self.policy]
            case ('POST', 'alerts'): return 200, {}
            case ('POST', 'twins'): return 200, self.add(body)
            case ('GET', 'twins', t): return 200, self.twins[t]
            case ('PUT', 'twins', t) | ('PATCH', 'twins', t, 'state'): self.twins[t].update({k: v for k, v in body.items() if v is not None}); return 200, self.twins[t]
            case ('GET', 'twins', t, 'universal-schema', *_): return 200, dict(value=self.twins[t]['universal_schema'], path='')
            case ('PATCH', 'twins', t, 'sensors', name):
                sensor = next(s for s in self.twins[t]['universal_schema']['sensors'] if s['name'] == name); patch = dict(body['patch'])
                sensor['parameters'].update(patch.pop('parameters', {})); sensor.update(patch); return 200, dict(sensor=sensor)
        self.unknown.append((method, path)); return 404, dict(detail='not imitated')

    def add(self, body):
        asset = next(a for a in self.assets if a['uuid'] == body['asset_uuid'])
        t = dict(uuid=str(uuid.uuid4()), description='', created_at=DAY, updated_at=DAY, glb_file=None, splat_file=None, urdf_file=None, visual_asset_status={}, metadata={}, capabilities={}, control_setup_inherited=False,
                 scale_x=1.0, scale_y=1.0, scale_z=1.0, attach_offset_x=0.0, attach_offset_y=0.0, attach_offset_z=0.0, attach_offset_rotation_w=1.0, attach_offset_rotation_x=0.0,
                 attach_offset_rotation_y=0.0, attach_offset_rotation_z=0.0, asset=asset['name'], universal_schema=dict(sensors=[json.loads(json.dumps(self.lens))] if 'Camera' in asset['name'] else []))
        if 'Camera' in asset['name']:
            t['capabilities'] = dict(sensors=[self.lens])
        t.update({k: v for k, v in body.items() if v is not None}); self.twins[t['uuid']] = t
        return t

    def zip(self):
        """The five placed items as a MuJoCo scene, built only from what the SDK sent."""
        root = ET.Element('mujoco'); ET.SubElement(root, 'compiler', angle='radian', autolimits='true')
        world, motors = ET.SubElement(root, 'worldbody'), ET.SubElement(root, 'actuator'); s = lambda v: ' '.join(f'{x:.9g}' for x in v)
        wxyz = lambda q: s([q[3], *q[:3]])
        for t in self.twins.values():
            p, q = [t[f'position_{k}'] for k in 'xyz'], [t[f'rotation_{k}'] for k in 'xyzw']; body = ET.SubElement(world, 'body', name=t['name'], pos=s(p), quat=wxyz(q))
            if t['asset'].startswith('proof-'):
                if not t['fixed_base']:
                    ET.SubElement(body, 'freejoint')
                link = ET.parse(kin.HERE/'scene'/f"{t['asset'][6:]}.urdf").getroot().find('link')
                i = link.find('inertial'); o = i.find('origin'); inertia = i.find('inertia').attrib
                ET.SubElement(body, 'inertial', pos=o.get('xyz') if o is not None else '0 0 0', mass=i.find('mass').get('value'), diaginertia=' '.join(inertia[k] for k in ('ixx', 'iyy', 'izz')))
                for c in link.findall('collision'):
                    ET.SubElement(body, 'geom', type='box', pos=c.find('origin').get('xyz'), size=s([float(v)/2 for v in c.find('geometry/box').get('size').split()]), friction='0.68' if 'block' in t['asset'] else '0.72')
            elif 'Camera' in t['asset']:
                lens = t['universal_schema']['sensors'][0]; o = lens.get('offset') or lens['pose']; v = lens['parameters']
                ET.SubElement(body, 'camera', name=f"{t['name']}_{lens['name']}", pos=s(o['position'][k] for k in 'xyz'), quat=s((o.get('rotation') or o['orientation'])[k] for k in 'wxyz'), fovy=f"{np.degrees(v['vfov_rad']):.9g}")
            else:
                for n, _, kind, xyz, rot, axis in kin.Arm([0, 0, 0], 0).chain:
                    body = ET.SubElement(body, 'body', pos=s(xyz), quat=wxyz(quaternion(rot))); ET.SubElement(body, 'geom', type='sphere', size='.01')
                    if kind != 'fixed':
                        ET.SubElement(body, 'joint', name=n, axis=s(axis)); ET.SubElement(motors, 'motor', joint=n)
                jaw = ET.SubElement(body, 'body'); ET.SubElement(jaw, 'geom', type='sphere', size='.01'); ET.SubElement(jaw, 'joint', name='6', axis='0 0 1'); ET.SubElement(motors, 'motor', joint='6')
        out = io.BytesIO()
        with ZipFile(out, 'w') as z:
            z.writestr('mujoco_scene.xml', ET.tostring(root))
        return out.getvalue()
