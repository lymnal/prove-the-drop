import unittest
from release_lab import ex, trial

class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m=ex.mj.MjModel.from_xml_path(str(ex.SORT_SCENE))
        cls.c=ex.Cameras(cls.m)

    def test_invalid_evidence(self):
        for fault in ('missing','stale','mismatch'):
            for i in (5,17):
                with self.subTest(fault=fault,case=i):
                    steps=trial(ex.protocol()[i-1],self.m,self.c,None,fault)['steps']
                    self.assertEqual(len(steps),1)
                    self.assertEqual(steps[0]['result']['decision'],'review')
                    self.assertFalse(steps[0]['result']['retry'])

    def test_control_and_recovery(self):
        for i,expected in ((5,['miss','done']),(17,['done'])):
            steps=trial(ex.protocol()[i-1],self.m,self.c,None)['steps']
            self.assertEqual([s['result']['decision'] for s in steps],expected)
            self.assertTrue(steps[-1]['truth']['success'])
            self.assertFalse(steps[-1]['result']['retry'])
