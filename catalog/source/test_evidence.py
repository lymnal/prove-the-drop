import unittest,json
from pathlib import Path
from fault_audit import audit
from metrics import counts
from twin_input import digest
class Validation(unittest.TestCase):
    def test_sensor_loss(self):
        rows=audit(Path('evidence'))
        self.assertEqual(len(rows),42)
        for row in rows:
            self.assertIsNone(row['action'])
            self.assertNotEqual(row['decision'],'done')
    def test_frozen_inputs(self):
        d=json.loads(Path('evidence/manifest.json').read_text())
        for name,h in d['inputs'].items():
            self.assertEqual(h,digest(Path(name)),name)
        self.assertEqual(d['design_sha256'],digest(Path('evidence/design.json')))
    def test_ledger(self):
        rows=list(map(json.loads,Path('evidence/trials.jsonl').read_text().splitlines()))
        self.assertEqual(len(rows),472)
        self.assertEqual([r['scenario'] for r in rows],json.loads(Path('evidence/design.json').read_text()))
        for r in rows:
            self.assertIn(len(r['steps']),(1,2))
            if len(r['steps'])==2:
                self.assertGreater(r['steps'][1]['time_ms'],r['steps'][0]['time_ms'])
                self.assertIsNone(r['steps'][1]['action'])
        expected=json.loads(Path('evidence/metrics.json').read_text())['all']
        expected.pop('by_condition')
        self.assertEqual(counts(rows),expected)
