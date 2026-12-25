"""Bad records and unsupported inputs must fail loudly and never fall back to saved results."""
import copy, json, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest import mock
import pod

RAW = (pod.ENGINE/'catalog_run/ledger.jsonl').read_bytes()


class Records(unittest.TestCase):
    def bad(self, change, message, case=182):
        row = copy.deepcopy(pod.records()[case-1]); change(row)
        with self.assertRaisesRegex(ValueError, message): pod.check_row(row, case)

    def test_all_saved_records_pass(self):
        self.assertEqual(len(pod.parse(RAW, pod.DIGEST)), 240)

    def test_corrupt_or_stale_ledger(self):
        for raw, message in ((RAW[:-1], 'Benchmark changed'), (RAW.replace(b'231.0', b'230.0', 1), 'Benchmark changed')):
            with self.assertRaisesRegex(ValueError, message): pod.parse(raw, pod.DIGEST)
        with self.assertRaisesRegex(ValueError, 'Incomplete ledger'): pod.parse(b'\n'.join(RAW.splitlines()[:-1]))
        with self.assertRaisesRegex(ValueError, 'not valid JSON'): pod.parse(RAW[:-40])
        lines = RAW.splitlines(); lines[4], lines[5] = lines[5], lines[4]
        with self.assertRaisesRegex(ValueError, 'ID mismatch'): pod.parse(b'\n'.join(lines))

    def test_mismatched_id(self):
        self.bad(lambda r: r['case'].update(id=181), 'ID mismatch')
        self.bad(lambda r: r['case'].update(id='182'), 'ID mismatch')

    def test_nonfinite(self):
        for v in (float('nan'), float('inf')): self.bad(lambda r: r['first'].update(z=v), 'Nonfinite')
        self.bad(lambda r: r['arms']['return']['observations'][1].update(top=float('nan')), 'Nonfinite')

    def test_order(self):
        self.bad(lambda r: r['arms']['return']['observations'].reverse(), 'out of order')
        self.bad(lambda r: r['arms']['return']['observations'][0].update(time=r['first']['time']), 'out of order')
        self.bad(lambda r: r['arms']['blind'].update(seconds=.1), 'elapsed time')

    def test_missing_frames(self):
        self.bad(lambda r: r['arms']['return']['observations'].pop(), 'before and after', 5)
        self.bad(lambda r: r['arms']['return']['observations'][1].update(top=None), 'without a side frame', 5)
        self.bad(lambda r: r['first'].pop('top'), 'missing measurement')

    def test_units(self):
        self.bad(lambda r: r['first'].update(angle=31.5), 'radians')
        self.bad(lambda r: r['first'].update(z=27.1), 'metres')
        self.bad(lambda r: r['first'].update(top=900.), 'outside the image')

    def test_score_flags(self):
        self.bad(lambda r: r['arms']['static'].update(verified=True, wrong=False), 'inconsistent')

    def test_fresh_results_never_fall_back(self):
        row = copy.deepcopy(pod.records()[4])
        self.assertEqual(pod.fresh([row], [5]), [row])
        for result, ids in (([], [5]), ([row], [182]), ([row, row], [5, 182]), ({}, [5])):
            with self.assertRaises(ValueError): pod.fresh(result, ids)
        row['case']['tau'] = .5
        with self.assertRaisesRegex(ValueError, 'No fallback'): pod.fresh([row], [5])

    def test_rerun_with_bad_worker_output(self):
        if not pod.URDF.is_file(): self.skipTest('needs inbox/CybModSO101.urdf')
        real = json.dumps([pod.records()[4]])
        for out in ('', 'null', real):                         # last one: right trial, but 182 was requested
            with mock.patch.object(pod.subprocess, 'run', return_value=mock.Mock(returncode=0, stdout=out, stderr='')):
                with self.assertRaises(ValueError): pod.simulate('catalog', [182])
        with mock.patch.object(pod.subprocess, 'run', return_value=mock.Mock(returncode=1, stdout=real, stderr='boom')):
            with self.assertRaisesRegex(ValueError, 'no fallback'): pod.simulate('catalog', [5])

    def test_missing_or_wrong_model_stops(self):
        with tempfile.TemporaryDirectory() as d:
            wrong = Path(d)/'CybModSO101.urdf'
            with mock.patch.object(pod, 'URDF', wrong):
                with self.assertRaisesRegex(ValueError, 'pinned'): pod.simulate('catalog', [5])
                wrong.write_text('<robot/>')
                with self.assertRaisesRegex(ValueError, 'pinned'): pod.simulate('catalog', [5])
            with mock.patch.object(pod, 'SCENE', Path(d)/'scene.zip'):
                with self.assertRaisesRegex(ValueError, 'No fallback'): pod.simulate('export', [5])

    def test_unsupported_scenes(self):
        body = '<body name="a"><joint name="{0}"/></body>'
        cases = {
            'two arms or unnamed joints': '<mujoco><worldbody>'+body.format('x')+'</worldbody></mujoco>',
            'free block': '<mujoco><worldbody><body><freejoint/></body></worldbody></mujoco>',
            'extra constraint': '<mujoco><worldbody/><equality><weld/></equality></mujoco>'}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'scene.zip'
            for name, xml in cases.items():
                with zipfile.ZipFile(p, 'w') as z: z.writestr('mujoco_scene.xml', xml)
                self.assertFalse(pod.inspect_zip(p)['arm_only_candidate'], name)
                with mock.patch.object(pod, 'SCENE', p), self.assertRaises(ValueError): pod.simulate('export', [5])
            for xml in ('<robot/>', '<!DOCTYPE x><mujoco><worldbody/></mujoco>', '<mujoco><worldbody><composite/></worldbody></mujoco>'):
                with zipfile.ZipFile(p, 'w') as z: z.writestr('mujoco_scene.xml', xml)
                with self.assertRaises(ValueError): pod.inspect_zip(p)

    def test_cli_error_is_visible(self):
        r = subprocess.run([sys.executable, str(pod.ROOT/'pod.py'), 'trial', '241'], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (2, '')); self.assertIn('1 through 240', r.stderr)


if __name__ == '__main__': unittest.main()
