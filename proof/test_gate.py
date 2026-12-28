"""Offline regression tests. Run python3 -m unittest proof.test_gate."""
from dataclasses import replace
import unittest
from .gate import verify_release,Evidence
from .audit import verify_replay

class GateTests(unittest.TestCase):
    good=Evidence(True,True,True,52.,1.55,765,533)

    def test_approved(self):
        for d in (47.,52.,57.):
            self.assertEqual(verify_release(replace(self.good,lift_mm=d),window_s=1.8).verdict,'done')

    def test_ambiguous_or_corrupt(self):
        for k,values in dict(lift_mm=[None,0,46.99,57.01,float('nan'),'52',True],
                  over_tray=[False,1,None],post_valid=[False,None,1],post_approved=[False,1,None],
                  interval_s=[None,0,-2,1.801,float('inf'),True],
                  side_delta=[None,-1,39,21601,True,41.5],desk_delta=[None,-1,39,21601,True,41.5]).items():
            for v in values:
                with self.subTest(field=k,value=v):
                    self.assertEqual(verify_release(replace(self.good,**{k:v}),window_s=1.8).verdict,'review')

    def test_invalid_settings(self):
        for kwargs in [dict(window_s=0),dict(window_s=46),dict(window_s=float('nan')),dict(window_s=1.8,target_mm=53),
                       dict(window_s=1.8,require_desk=0)]:
            self.assertEqual(verify_release(self.good,**kwargs).verdict,'review')

    def test_historical_side_only_policy(self):
        still=replace(self.good,desk_delta=0)
        self.assertEqual(verify_release(still,window_s=1.8,require_desk=False).verdict,'done')
        self.assertEqual(verify_release(still,window_s=1.8).verdict,'review')

    def test_held_and_frozen(self):
        self.assertEqual(len(verify_replay()),6)
