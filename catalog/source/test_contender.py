import json, tempfile, unittest
from pathlib import Path
import experiment as ex
from compare import episode,protocol
from recovery import plan
from metrics import counts
from twin_input import load_scene
import test_twin
from playground import load

class Bench(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model=ex.mj.MjModel.from_xml_path(str(ex.SORT_SCENE))
        cls.cam=ex.Cameras(cls.model)
        cls.cases=protocol()
    def replay(self,suite,i):
        row=next(x for x in self.cases if x['suite']==suite and x['id']==i)
        return episode(row,self.model,self.cam)['steps']
    def test_decoys(self):
        held,after=self.replay('height',1)
        self.assertEqual(held['decisions'],dict(camera='done',encoder='miss',combined='miss'))
        self.assertFalse(held['truth']['success'])
        self.assertTrue(after['truth']['success'])
        self.assertIsNone(after['action'])
        good,=self.replay('height',2)
        self.assertTrue(good['truth']['success'])
        self.assertIsNone(good['action'])
    def test_repick(self):
        for n,kind in [(1,'other_tray'),(8,'pickup')]:
            before,after=self.replay('original',n)
            self.assertEqual(before['decisions'],dict(camera='miss',encoder='done',combined='miss'))
            self.assertEqual(before['action']['action'],kind)
            self.assertTrue(after['truth']['success'])
            self.assertEqual(after['decisions']['combined'],'done')
            self.assertIsNone(after['action'])
    def test_refuse(self):
        r=dict(decision='miss',retry=False,rgb=dict(reason='outside target footprint',desk=dict(x=10,y=10,pixels=1000)))
        self.assertIsNone(plan(r,.55,'red_tray'))
        r['rgb']['desk'].update(x=451,y=289)
        self.assertIsNone(plan(r,.23,'red_tray'))
        r['decision']='review'
        self.assertIsNone(plan(r,.55,'red_tray'))
    def test_packaged_trajectories(self):
        self.assertEqual([len(load(k)) for k in (5,17)],[222,182])
    def test_input_pair_required(self):
        with self.assertRaises(ValueError):load_scene(Path('.'),Path('missing.zip'),None)
    def test_fixture_controls(self):
        fixture=test_twin.TwinTests()
        fixture.setUp()
        try:
            fixture.fixture()
            load_scene(fixture.path,fixture.path/'scene.zip',fixture.arm)
            origin=json.loads((fixture.path/'origin.json').read_text())
            self.assertFalse(origin['cloud_execution'] or origin['authenticated_origin'])
            self.assertEqual(origin['controls_passed'],[5,17])
        finally:
            fixture.doCleanups()

if __name__=='__main__': unittest.main()
