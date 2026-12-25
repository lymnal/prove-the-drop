"""Forward kinematics of the public SO-101 URDF in plain numpy. No simulator."""
import json
from pathlib import Path
from xml.etree import ElementTree as ET
import numpy as np

HERE = Path(__file__).resolve().parent
URDF = HERE.parent/'catalog'/'source'/'model'/'CybModSO101.urdf'
TOOL = np.array([.014, 0, -.092])                 # pinch point in the gripper link, from pick_place.py
NAMES = ('shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll', 'gripper')


def _rpy(r, p, y):
    (cr, cp, cy), (sr, sp, sy) = np.cos([r, p, y]), np.sin([r, p, y])
    return np.array([[cy*cp, cy*sp*sr-sy*cr, cy*sp*cr+sy*sr], [sy*cp, sy*sp*sr+cy*cr, sy*sp*cr-cy*sr], [-sp, cp*sr, cp*cr]])


def _spin(axis, angle):
    x, y, z = axis/np.linalg.norm(axis)
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3)+np.sin(angle)*K+(1-np.cos(angle))*K@K


class Arm:
    def __init__(self, base_xyz, base_yaw, urdf=URDF):
        self.R, self.t = _spin(np.array([0, 0, 1.]), base_yaw), np.asarray(base_xyz, float)
        parent = {}
        num = lambda e, k, d: np.array([float(v) for v in ((e.get(k) if e is not None else None) or d).split()])
        for j in ET.parse(urdf).getroot().findall('joint'):
            o = j.find('origin')
            parent[j.find('child').get('link')] = (j.get('name'), j.find('parent').get('link'), j.get('type'),
                                                   num(o, 'xyz', '0 0 0'), _rpy(*num(o, 'rpy', '0 0 0')), num(j.find('axis'), 'xyz', '1 0 0'))
        link, chain = 'gripper', []
        while link in parent:
            chain.append(parent[link]); link = parent[link][1]
        self.chain = chain[::-1]
        if [c[0] for c in self.chain if c[2] != 'fixed'] != ['1', '2', '3', '4', '5']:
            raise ValueError('Unexpected arm description')

    def tool(self, joints):
        """Pinch point in the scene frame, metres, from five arm angles in radians."""
        R, t, q = self.R, self.t, iter(joints)
        for _, _, kind, xyz, rot, axis in self.chain:
            t, R = t+R@xyz, R@rot
            if kind != 'fixed':
                R = R@_spin(axis, next(q))
        return t+R@TOOL


def scene():
    return json.loads((HERE/'scene.json').read_text())


def arm(spec=None):
    a = (spec or scene())['arm']
    return Arm(a['position_m'], a['yaw_rad'])


def project(camera, p):
    """Pixel of a scene point in a described camera (720 x 480)."""
    eye = np.asarray(camera['position_m'], float)
    f = np.asarray(camera['forward'], float); r = np.asarray(camera['right'], float)
    v = np.asarray(p, float)-eye
    k = 240/np.tan(np.deg2rad(camera['fovy_deg']/2))
    return 359.5+k*(v@r)/(v@f), 239.5-k*(v@np.cross(r, f))/(v@f)


def top_edge(spec, z):
    """Expected side-view row of the block's highest visible edge when its centre is at height z."""
    (x, y, _), (w, _, h) = spec['block']['position_m'], spec['block']['size_m']
    return project(spec['cameras']['side'], [x-w/2, y, z+h/2])[1]
