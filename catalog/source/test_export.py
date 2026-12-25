import unittest, json,tempfile
from pathlib import Path
from unittest.mock import patch
import test_twin,compare,metrics

class ExportSmoke(unittest.TestCase):
    def test_three_policies_from_fixture(self):
        fixture=test_twin.TwinTests()
        fixture.setUp()
        try:
            fixture.fixture()
            path=fixture.path/'scores'
            sample=[r for r in compare.protocol() if (r['suite'],r['id']) in {
                ('original',1),('original',3),('original',8),('original',14),('height',1),('height',2),('shift',1),('shift',25)}]
            with patch.object(compare,'protocol',return_value=sample):
                compare.run(path,fixture.path/'scene.zip',fixture.arm)
            self.assertFalse(json.loads((path/'origin.json').read_text())['cloud_execution'])
            rows=metrics.report(path)['all']
            self.assertEqual(rows['scored'],8)
            self.assertEqual(rows['camera']['false_done'],1)
            self.assertEqual(rows['encoder']['false_done'],2)
            self.assertEqual(rows['combined']['false_done'],0)
            self.assertEqual(rows['final_placed'],8)
        finally:fixture.doCleanups()
