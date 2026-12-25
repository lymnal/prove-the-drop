import unittest
from lift_policy import classify
from separation import verify_separation
class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.b=dict(time=1.,top=231.,decision='done',z=.027)
        self.a=dict(self.b,time=1.75,z=.042)
    def test_moving_block(self):
        a=dict(self.a,top=215,decision='miss',reason='block above resting height')
        self.assertEqual(classify(self.b,a),'retained')
        self.assertEqual(classify(self.b,dict(a,reason='other')),'review')
    def test_stationary(self):
        self.assertEqual(classify(self.b,self.a),'done')
        self.assertEqual(classify(self.b,dict(self.a,top=227)),'done')
    def test_inconclusive(self):
        for k,v in [('top',226),('top',None),('top',float('nan')),('time',1.),('time',3.),('z',.027),('z',.05),('decision','review')]:
            self.assertEqual(classify(self.b,dict(self.a,**{k:v})),'review')
    def test_long_probe(self):
        a=dict(self.a,z=.057,time=2.2)
        self.assertTrue(verify_separation(self.b,a))
        for k,v in [('top',226),('top',None),('time',1.),('time',3.),('z',.04),('decision','review')]:
            self.assertFalse(verify_separation(self.b,dict(a,**{k:v})))
