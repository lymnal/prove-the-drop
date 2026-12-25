"""The scene Cyberwave exported: motion clears the tray, and light level does not change a verdict. Skipped without the private download."""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE/'tests')]
import calibrate
import check as C
import exported
import kin
import link
import rehearse as H
import runner

SCENE = sorted((HERE/'setup').glob('*/scene.zip'))


@unittest.skipUnless(SCENE, 'no exported scene here')
class Exported(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.tmp)

    def rehearse(self, **k):
        with contextlib.redirect_stdout(io.StringIO()):
            return H.main(self.tmp/'r', exported.station(**k), 'test')

    def test_six_runs_in_half_light(self):
        self.assertTrue(self.rehearse(style='mujoco', tweak=lambda m: exported.light(m, .5)))

    def test_near_darkness_stops_at_the_trial(self):
        with self.assertRaisesRegex(SystemExit, 'too dark'):
            self.rehearse(style='mujoco', tweak=lambda m: exported.light(m, .3))

    def test_fingers_never_touch_the_tray(self):
        s = exported.station(); hits, m = [], s.model
        ours = {i for i in range(m.nbody) if m.body(i).name == 'gripper' or m.body(i).name.endswith('__jaw')}
        tray = {i for i in range(m.nbody) if m.body(i).name.endswith('__tray')}
        self.assertTrue(len(ours) == 2 and len(tray) == 1)
        import stand_in as S
        report = S.World.report

        def watch(w):
            for c in w.d.contact[:w.d.ncon]:
                a, b = m.geom_bodyid[c.geom1], m.geom_bodyid[c.geom2]
                if c.dist < 0 and ((a in ours and b in tray) or (b in ours and a in tray)):
                    hits.append(w.now())
            return report(w)
        S.World.report = watch; self.addCleanup(setattr, S.World, 'report', report)
        info, _ = H.play('trial', self.tmp, s=s)
        self.assertEqual((info['status'], hits), ('finished', []))

    def test_changed_download_is_refused(self):
        shutil.copy(SCENE[-1], self.tmp/'scene.zip'); (self.tmp/'export.json').write_text(json.dumps(dict(sha256='0'*64)))
        with self.assertRaisesRegex(SystemExit, 'not the file'):
            exported.read(self.tmp/'scene.zip')


TRIAL = HERE/'evidence'/'trial'


@unittest.skipUnless(TRIAL.exists(), 'no hosted trial here')
class FirstTrial(unittest.TestCase):
    """What the first hosted run recorded has to be caught, and its pictures have to be readable."""
    def test_placed_joints_are_noticed_in_the_first_move(self):
        sent = [json.loads(l)['tx'] for l in (TRIAL/'commands.jsonl').read_text().splitlines()]
        l = link.Link(None, {}, runner.RealClock); l.local = {f'_{i}': n for i, n in enumerate(kin.NAMES, 1)}
        for r in map(json.loads, (TRIAL/'joints.jsonl').read_text().splitlines()):
            if r['rx'] < sent[0]+3:
                l._joint(r['message'])
        self.assertLess(l.driven(), .2)

    def test_real_pictures_are_read(self):
        x, y, _ = kin.scene()['tray']['position_m']; b = json.loads((TRIAL/'block.jsonl').read_text().splitlines()[300])['message']['position']
        for v, up in (('desk', 0.), ('side', .012)):
            im, cam = runner.decode((TRIAL/f'look_1_{v}.jpg').read_bytes()), kin.scene()['cameras'][v]
            at = kin.project(cam, [b['x'], b['y'], b['z']+up]); self.assertEqual((im.shape, calibrate.exposure(im, at)), ((480, 720, 3), 1.))
            u, w = (int(round(k)) for k in kin.project(cam, [x+.054, y-.049, 0.]))
            seen, _ = C.E.locate(C.E.Image.fromarray(im), im[w-12:w+12, u-12:u+12], (u, w))
            self.assertLess(abs(seen['x']-at[0]), 3)


class Light(unittest.TestCase):
    def test_study_pictures_are_left_alone(self):
        z = json.loads((HERE/'rehearsal'/'calibration.json').read_text()); self.assertEqual(z['gain'], dict(desk=1., side=1.))
        im = np.arange(27, dtype=np.uint8).reshape(3, 3, 3); self.assertIs(C.brighten(im, 1.), im)

    def test_factor_follows_the_light(self):
        im = np.zeros((480, 720, 3), np.uint8); im[230:260, 340:370] = (10, 36, 83)
        self.assertAlmostEqual(calibrate.exposure(im, (355, 245)), 150/83, 2)
        with self.assertRaisesRegex(SystemExit, 'not found'):
            calibrate.exposure(im, (100, 100))

    def test_empty_gripper_stays_above_the_block(self):
        sent = [json.loads(l)['sent'] for l in (HERE/'rehearsal'/'trial'/'commands.jsonl').read_text().splitlines()]
        tip = [kin.arm().tool([c[n] for n in kin.NAMES[:5]])[2]*1000 for c in sent]
        top = max(range(len(tip)), key=lambda i: (abs(tip[i]-79) < .5, i))
        self.assertGreater(min(tip[top:]), 55)


if __name__ == '__main__':
    unittest.main()
