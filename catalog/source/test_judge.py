from pathlib import Path
import unittest,tempfile,json,zipfile
from unittest.mock import patch
import judge,test_twin,build_judge
class JudgeTest(unittest.TestCase):
    def test_ledger(self):
        rows,table,csv=build_judge.collect()
        self.assertEqual(961,len(csv.splitlines()))
        self.assertEqual(table['return'],[155,0,187,2.44])
        for r in rows:
            stop,ret=r['arms']['stop_high'],r['arms']['return']
            self.assertEqual(stop['verified'],ret['verified'])
            self.assertFalse(stop['supported'] and not ret['supported'])
    def test_compatible_export(self):
        f=test_twin.TwinTests()
        f.setUp()
        try:
            f.fixture()
            self.assertEqual(judge.detect(f.path/'scene.zip'),f.arm)
            folder=f.path/'results'
            result=judge.report(folder,f.path/'scene.zip')
            origin=json.loads((folder/'evidence.json').read_text())['origin']
            self.assertFalse(origin['hosted_execution'] or origin['authenticated_origin'])
            self.assertEqual(result['return']['verified'],1)
            self.assertEqual(result['blind']['verified'],2)
            self.assertEqual(result['return']['supported'],3)
            self.assertNotIn(f.arm,(folder/'report.html').read_text())
        finally:f.doCleanups()
    def test_no_silent_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            with zipfile.ZipFile(p/'unrelated.zip','w') as z:z.writestr('mujoco_scene.xml','<mujoco/>')
            with self.assertRaises(ValueError):judge.report(p/'report',p/'unrelated.zip')
            self.assertFalse((p/'report/report.html').exists())

class Preview(unittest.TestCase):
    def setUp(self):
        import preview
        from unittest.mock import Mock
        from uuid import uuid4
        self.cw=Mock()
        self.arm=self.cw.twin.return_value
        self.arm.environment_id=str(uuid4())
        self.arm.uuid=str(uuid4())
        self.cw.config.runtime_mode='simulation'
        self.arm.joints.list.return_value=preview.NAMES
        self.view=dict.fromkeys(preview.NAMES,0.)
        self.arm.joints.get.return_value=self.view
        self.arm.joints.set.side_effect=lambda pose,degrees:self.view.update(pose)
    def play(self,name):
        import preview
        return preview.run(self.cw,self.arm.environment_id,self.arm.uuid,name,lambda _:None)
    def test_five_clips(self):
        import preview
        for name in preview.CLIPS:
            out=self.play(name)
            self.assertEqual(out['restore_error_rad'],0.)
            self.assertEqual(out['endpoint_error_rad'],0.)
            self.assertFalse(out['release_verified'])
    def test_routing(self):
        self.cw.config.runtime_mode='hardware'
        with self.assertRaises(RuntimeError):self.play('review')
        self.arm.joints.set.assert_not_called()
    def test_target_change(self):
        self.arm.joints.set.side_effect=lambda *a,**kw:setattr(self.cw.config,'runtime_mode','unknown')
        with self.assertRaises(RuntimeError):self.play('review')
        self.assertEqual(self.arm.joints.set.call_count,1)
