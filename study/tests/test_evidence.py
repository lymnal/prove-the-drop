"""Bad sensor data must end in review, never in approval."""
import dataclasses
import json
import sys
import unittest
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import bench as B
import policies as P
from evidence import Frame, Reader, Reading

CFG = P.Config(**json.loads((HERE/'candidate.json').read_text()))
CLEAN = dict(sigma=0., shift_px=0, gain=1., cam_mm=dict(desk=[0, 0, 0], side=[0, 0, 0]), occlude='none', p_blip=0., occ_px=[20, 20],
             occ_at=[0, 0], p_late=0., delay_ms=0., jaw_sigma=0., enc_sigma=0.)


def case(**k):
    return dict(dict(id=1, layout='B', family='park', kind='parked_low', persistent=False, tau=.01, break_mm=None, gap=1.3, z=26.5,
                     target='red_tray', color='blue', offset=[0, 0, 0], tray_mm=[0, 0], seed=5, sensor=CLEAN), **k)


class Bad(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = B.Station('B'); cls.t = B.Trial(cls.s, case()); cls.t.run('x', P.forced_probe)
        cls.pk = [v[0] for v in cls.t.cache.values()]

    def read(self, *packets):
        r = Reader(self.t.cal, self.s.tool, 'red_tray', self.t.t_release)
        return [r.read(p) for p in packets]

    def test_good_baseline(self):
        a, b, c = self.read(*self.pk)
        self.assertEqual([x.decision for x in (a, b, c)], ['done']*3)
        self.assertTrue(P.separated(b, c)); self.assertTrue(P.alive(b, c))

    def test_corruptions_go_to_review(self):
        p = self.pk[0]; R = dataclasses.replace
        fr = lambda f, **k: R(f, **k)
        bad = dict(
            stale=R(p, desk=fr(p.desk, t=p.now-.3)), stale_side=R(p, side=fr(p.side, t=p.now-.3)), future=R(p, desk=fr(p.desk, t=p.now+.1)),
            missing_desk=R(p, desk=None), missing_side=R(p, side=None), nan_time=R(p, side=fr(p.side, t=float('nan'))),
            float_image=R(p, desk=fr(p.desk, image=p.desk.image.astype(float))), small=R(p, side=fr(p.side, image=p.side.image[::2, ::2])),
            jaw_nan=R(p, jaw=float('nan')), jaw_degrees=R(p, jaw=float(np.degrees(.55))), jaw_none=R(p, jaw=None), joints_short=R(p, joints=p.joints[:4]),
            joint_nan=R(p, joints=(float('nan'),)+p.joints[1:]), encoder_late=R(p, t_enc=p.now-.2), before_release=R(p, desk=fr(p.desk, t=self.t.t_release-.01)),
            skewed=R(p, side=fr(p.side, t=p.now-.2)))
        for k, x in bad.items():
            r, = self.read(x)
            self.assertEqual(r.decision, 'review', k); self.assertFalse(r.valid, k)

    def test_replayed_or_reordered_frames(self):
        a, b = self.read(self.pk[0], self.pk[0]); self.assertEqual((a.decision, b.decision), ('done', 'review'))
        a, b = self.read(self.pk[1], self.pk[0]); self.assertEqual(b.decision, 'review')

    def test_joint_unit_error_blocks_motion(self):
        r, = self.read(dataclasses.replace(self.pk[0], joints=tuple(np.degrees(self.pk[0].joints).tolist())))
        self.assertFalse(P.over_tray(r, self.t.cal.centers['red_tray']))

    def test_separation_rule(self):
        base = Reading(t=1., camera='done', decision='done', reason='', jaw=.55, xyz=(.2, -.1, .027), top=231., gap=0., contained=True, valid=True)
        up = lambda **k: dataclasses.replace(base, **{**dict(t=2.2, xyz=(.2, -.1, .079)), **k})
        self.assertTrue(P.separated(base, up(), 52.))
        for bad in (up(top=226.), up(top=None), up(xyz=None), up(xyz=(.2, -.1, .057)), up(decision='review'), up(t=1.), up(t=2.6), up(xyz=(.2, -.1, 52.027))):
            self.assertFalse(P.separated(base, bad, 52.))


class Behaviour(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = B.Station('B')
        cls.cand = staticmethod(lambda a, b, c: P.adaptive(a, b, c, CFG))

    def go(self, f, **k):
        return B.Trial(self.s, case(**k)).run('t', f)[0]

    def test_soft_bond_beats_short_lift_not_tall_lift(self):
        k = dict(family='adhesion', persistent=True, tau=.27)
        old, new = self.go(P.lift_return, **k), self.go(self.cand, **k)
        self.assertTrue(old['wrong']); self.assertFalse(new['wrong']); self.assertEqual((new['verdict'], new['supported']), ('review', True))

    def test_frozen_side_feed(self):
        k = dict(family='frozen', persistent=True, tau=.05)
        old, new = self.go(P.lift_return, **k), self.go(self.cand, **k)
        self.assertTrue(old['wrong']); self.assertFalse(new['wrong']); self.assertEqual(new['verdict'], 'review')

    def test_known_blind_spot_is_still_there(self):
        """Documents the limit: a bond softer than the tall lift can see is approved."""
        self.assertTrue(self.go(self.cand, family='adhesion', persistent=True, tau=.40)['wrong'])

    def test_ambiguous_height_is_reopened_in_place(self):
        k = dict(family='jaw', kind='held_low', z=27.2)
        old, new = self.go(P.lift_return, **k), self.go(self.cand, **k)
        self.assertEqual((old['verdict'], old['actions']), ('review', [])); self.assertTrue(new['verified'])
        self.assertFalse(self.go(self.cand, persistent=True, **k)['verdict'] == 'done')

    def test_lost_side_view_never_approves_and_stops_moving(self):
        r = self.go(self.cand, sensor=dict(CLEAN, p_late=1.))
        self.assertEqual((r['verdict'], r['actions']), ('review', ['Wait']))

    def test_time_budget(self):
        for k in (dict(family='adhesion', persistent=True, tau=.05), dict(family='jaw', kind='held_low', persistent=True)):
            self.assertLessEqual(self.go(self.cand, **k)['seconds'], P.LIMIT_S)


if __name__ == '__main__':
    unittest.main()
