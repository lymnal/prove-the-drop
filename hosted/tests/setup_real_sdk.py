"""The real Cyberwave SDK against local_platform.py. Run with .venv-cyberwave. No network beyond this computer, no account."""
import inspect
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
for k in [k for k in os.environ if k.startswith('CYBERWAVE')]:
    del os.environ[k]
import cyberwave
import setup_scene as S
from local_platform import LENS, Platform

SCENE = json.loads((HERE.parent/'scene.json').read_text())
WRITES = ('POST', 'PUT', 'PATCH', 'DELETE')


class Setup(unittest.TestCase):
    def world(self, **kw):
        p = Platform(**kw); self.addCleanup(p.close)
        cw = cyberwave.Cyberwave(base_url=p.url, api_key='local-test-only', mode='simulation', mqtt_host='127.0.0.1', mqtt_port=9); self.addCleanup(cw.disconnect)
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        return p, cw, Path(d.name)

    def refuses(self, words, p, cw, d):
        with self.assertRaisesRegex(S.Refused, words):
            S.create(cw, SCENE, d/'out', d/'target.json', lambda _: None)
        self.assertFalse((d/'target.json').exists())
        return [c for c in p.calls if c[0] in WRITES]

    def test_builds_the_exact_scene_and_starts_nothing(self):
        p, cw, d = self.world(); said = []
        S.create(cw, SCENE, d/'out', d/'target.json', said.append)
        self.assertEqual(p.unknown, [])
        self.assertFalse([c for c in p.calls if c[0] in WRITES and 'simulation' in c[1]], 'a simulation call was made')
        self.assertIsNone(cw._mqtt_client, 'the robot message channel was opened')
        target = json.loads((d/'target.json').read_text()); names = {k: p.twins[target[k]]['name'] for k in ('arm', 'block', 'desk', 'side')}
        self.assertEqual(names, {k: S.ITEMS[k] for k in names}); self.assertEqual(len(p.twins), 5)
        self.assertEqual(p.twins[target['arm']]['controller_policy_uuid'], p.policy['uuid'])
        self.assertEqual({t['name']: t['fixed_base'] for t in p.twins.values() if not t['fixed_base']}, {'proof_block': False})
        self.assertEqual((d/'target.json').stat().st_mode & 0o777, 0o600)
        everything = ' '.join(said)
        self.assertFalse([i for i in [*p.twins, target['environment_id'], 'local-test-only'] if i in everything], 'an ID or key was printed')
        for f in d.rglob('*.json'):
            self.assertNotIn('local-test-only', f.read_text())
        r = self.check(d)
        self.assertEqual(r.returncode, 0, r.stdout+r.stderr); print(r.stdout.splitlines()[-1])
        p.calls.clear(); self.assertEqual(self.rerun(p, cw, d), [])

    def check(self, d):
        return subprocess.run([str(HERE.parents[1]/'.venv/bin/python'), str(HERE.parent/'check_export.py'), str(d/'out'/'scene.zip')], capture_output=True, text=True)

    def test_wrong_scenes_are_caught(self):
        real = S.camera_pose
        def build(change):
            p, cw, d = self.world(); scene = json.loads(json.dumps(SCENE)); change(scene)
            S.create(cw, scene, d/'out', d/'target.json', lambda _: None)
            return self.check(d)
        cases = {'loose objects': lambda s: s['block'].update(fixed=True), 'tray outside': lambda s: s['tray']['position_m'].__setitem__(0, .206), 'robot first joint': lambda s: s['arm']['position_m'].__setitem__(1, 0.),
                 'robot direction': lambda s: s['arm'].update(yaw_rad=1.5), 'desk camera view': lambda s: s['cameras']['desk'].update(fovy_deg=58.72), 'side camera position': lambda s: s['cameras']['side']['position_m'].__setitem__(2, .110)}
        for what, change in cases.items():
            with self.subTest(what):
                r = build(change); self.assertEqual(r.returncode, 1, r.stderr); self.assertRegex(r.stdout, f'DIFFER {what}')
        with self.subTest('lens offset ignored'), mock.patch.object(S, 'camera_pose', lambda want, sensor: real(want, {})):
            self.assertRegex(build(lambda s: None).stdout, 'DIFFER desk camera direction')

    def rerun(self, p, cw, d):
        with self.assertRaisesRegex(S.Refused, 'already'):
            S.create(cw, SCENE, d/'again', d/'target.json', lambda _: None)
        return p.calls

    def test_refuses_before_changing_anything(self):
        for words, kw in [('workspace called', dict(ours=('Prove the Drop Sim', 'other'))), ('workspace called', dict(workspaces=2, ours=('My Workspace', 'mine'))), ('already exists', dict(environment=S.NAME)), ('proof-tray', dict(uploads=('proof-block',))), ('Private', dict(visibility='public'))]:
            with self.subTest(words):
                self.assertEqual(self.refuses(words, *self.world(**kw)), [])

    def test_other_workspaces_are_left_alone(self):
        p, cw, d = self.world(workspaces=3); before = json.dumps([p.projects, p.environments]); old = {x['uuid'] for x in p.projects+p.environments}
        S.create(cw, SCENE, d/'out', d/'target.json', lambda _: None); ours = p.spaces[0]['uuid']
        self.assertEqual(json.dumps([[x for x in xs if x['uuid'] in old] for xs in (p.projects, p.environments)]), before)
        made = [x for x in p.projects if x['uuid'] not in old]; self.assertEqual([x['workspace_uuid'] for x in made], [ours])
        self.assertEqual([x['project_uuid'] for x in p.environments if x['uuid'] not in old], [made[0]['uuid']])
        self.assertEqual([w for path, w in p.named if path.endswith('/projects')][0], [ours]); self.assertLessEqual({tuple(w or ()) for _, w in p.named}, {(), (ours,)})

    def test_older_camera_description(self):
        p, cw, d = self.world(lens=LENS); S.create(cw, SCENE, d/'out', d/'target.json', lambda _: None)
        r = self.check(d); self.assertEqual(r.returncode, 0, r.stdout+r.stderr)

    def test_misplaced_folder_stops_the_build(self):
        writes = self.refuses('another workspace', *self.world(workspaces=2, misplace=True))
        self.assertEqual([w[1] for w in writes], ['/api/v1/projects'])

    def test_live_mode_is_refused(self):
        p, cw, d = self.world(); cw.config.runtime_mode = 'live'
        self.assertEqual(self.refuses('simulation mode', p, cw, d), []); self.assertEqual(p.calls, [])

    def test_running_simulation_is_reported(self):
        p, cw, d = self.world(); p.running = [dict(simulation_id='x', status='running')]
        self.refuses('A SIMULATION IS RUNNING', p, cw, d)

    def test_no_key_and_redirected_address(self):
        for env, words in [({}, 'CYBERWAVE_API_KEY'), (dict(CYBERWAVE_API_KEY='x', CYBERWAVE_BASE_URL='http://127.0.0.1:9'), 'CYBERWAVE_BASE_URL')]:
            with mock.patch.dict(os.environ, env), mock.patch.object(sys, 'argv', ['setup_scene.py', 'create']), self.assertRaisesRegex(SystemExit, words):
                S.main()


    def test_errors_never_show_the_key(self):
        p, cw, d = self.world(); p.route = lambda *_: (500, dict(detail='broken'))
        with self.assertRaises(Exception) as caught:
            S.look(cw)
        self.assertIn('local-te', str(caught.exception)); self.assertNotIn('local', S.plain(caught.exception)); self.assertIn('500', S.plain(caught.exception))
        self.assertEqual(S.plain('Failed (401). key cw_abc123def\nAuthorization header: Bearer cw_abc12\u2026'), 'Failed (401). key cw_[hidden]')


class RunnerCalls(unittest.TestCase):
    """Every SDK call that link.py makes exists in the installed version with these arguments."""

    def test_signatures(self):
        import importlib
        from cyberwave.managers.simulations import Simulation, SimulationManager
        from cyberwave.mqtt_client import CyberwaveMQTTClient
        joints = importlib.import_module('cyberwave.twin.capabilities.joints').JointsHandle
        camera = importlib.import_module('cyberwave.twin.camera')
        me = object(); fits = lambda f, *a, **k: inspect.signature(f).bind(me, *a, **k)
        fits(SimulationManager.start, 'e', backend='mujoco', duration=1.0); fits(SimulationManager.list, 'e'); fits(SimulationManager.get_active, 'e'); fits(SimulationManager.stop, 'e', 's')
        fits(Simulation.refresh); fits(Simulation.wait_until_active, timeout=120); self.assertLessEqual({'simulation_id', 'status', 'backend'}, set(Simulation.__dataclass_fields__))
        fits(CyberwaveMQTTClient.subscribe, 't', print, no_local=True, subscriber_key='k'); fits(CyberwaveMQTTClient.connect); self.assertIsInstance(CyberwaveMQTTClient.connected, property)
        fits(CyberwaveMQTTClient.update_joints_state, 'u', {'_1': 0.0}, source_type='sim_tele', as_targets=True); fits(joints.list)
        self.assertTrue([c for c in vars(camera).values() if inspect.isclass(c) and hasattr(c, 'get_frame') and fits(c.get_frame, format='bytes')])

    def test_connect_accepts_the_built_scene(self):
        import link
        p = Platform(); self.addCleanup(p.close)
        cw = cyberwave.Cyberwave(base_url=p.url, api_key='local-test-only', mode='simulation', mqtt_host='127.0.0.1', mqtt_port=9); self.addCleanup(cw.disconnect)
        with tempfile.TemporaryDirectory() as d:
            S.create(cw, SCENE, Path(d)/'o', Path(d)/'t.json', lambda _: None); target = json.loads((Path(d)/'t.json').read_text())
        arm = p.twins[target['arm']]; arm['universal_schema'] = dict(joints=[dict(name=str(i), type='revolute') for i in range(1, 7)]); arm['capabilities'] = dict(has_joints=True, can_actuate=True, can_grip=True)
        cw._mqtt_client = channel = mock.MagicMock(connected=True)
        found = link.Link(cw, target, None); found.connect()
        channel.publish.assert_not_called()
        self.assertEqual(sorted(found.local), list('123456')); self.assertTrue(all(hasattr(c, 'get_frame') for c in found.cameras.values()))
        self.assertFalse([c for c in p.calls if c[0] == 'POST' and 'simulation' in c[1]])
        cw._mqtt_client = real = cyberwave.mqtt.CyberwaveMQTTClient.__new__(cyberwave.mqtt.CyberwaveMQTTClient); wire = []
        real.topic_prefix, real.source_type, real.publish = '', 'sim', lambda topic, message, *a, **k: wire.append((topic, message)) or True
        found.clock = mock.Mock(now=lambda: 0.); found.send(dict.fromkeys(link.NAMES, .25))
        (topic, message), = wire
        self.assertEqual((topic, message['source_type'], message['target_positions']), (f"cyberwave/joint/{target['arm']}/update", 'sim_tele', {str(i): .25 for i in range(1, 7)}))
        self.assertNotIn('positions', message); self.assertFalse(set('123456') & set(message)); cw._mqtt_client = channel
        kept = arm['controller_policy_uuid']; self.assertTrue(kept); arm['controller_policy_uuid'] = None; before = len(p.calls)
        with self.assertRaisesRegex(link.Abort, 'no controller attached'):
            link.Link(cw, target, None).connect()
        self.assertEqual({c[0] for c in p.calls[before:]}, {'GET'}); arm['controller_policy_uuid'] = kept
        p.twins[target['side']]['capabilities'] = {}
        with self.assertRaisesRegex(link.Abort, 'side item cannot return pictures'):
            link.Link(cw, target, None).connect()


if __name__ == '__main__':
    unittest.main()
