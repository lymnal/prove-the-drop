"""One failure at a time. Each must stop the run, stop the simulation, keep the files and never approve."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE/'tests')]
import rehearse as H
import runner as R
import stand_in as S
import verify as V

CAL = HERE/'rehearsal'/'calibration.json'
# failure -> words that must appear in the reason
STOPS = {
    'no_joints': 'no complete joint report', 'one_joint_missing': 'no complete joint report', 'joints_stop': 'no complete joint report',
    'echo_only': 'no complete joint report', 'turns_to_echo': 'no complete joint report', 'turns_to_echo_as_sim': 'repeats our command', 'arm_ignores': 'did not reach its target', 'hardware': 'real robot',
    'no_pictures': 'no picture', 'pictures_stop': 'no picture', 'stuck_side': 'did not change', 'stuck_desk': 'did not change',
    'picture_size': '640 x 480', 'places_joints': 'places the joints', 'no_speeds': 'no joint speeds', 'not_sent': 'could not be sent', 'turns_live': 'not in simulation mode', 'dies': 'the simulation is failed',
    'send_fails': 'publish timed out', 'ctrl_c': 'KeyboardInterrupt', 'never_starts': 'not active', 'start_times_out': 'no answer',
}
BEFORE_START = {'wrong_item': 'not the item', 'wrong_environment': 'not the item', 'odd_names': 'unknown joint names', 'already_running': 'already running', 'no_controller': 'no controller attached'}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.tmp)

    def play(self, which='2', fault=None, mode='simulation'):
        self.root = self.tmp/f'{fault}_{which}'; self.folder = self.root/f'run_{which}'
        return H.play(which, self.root, CAL, fault, mode)


class Stops(Base):
    def stopped(self, info, words, folder):
        self.assertEqual((info['status'], info['verdict']), ('stopped', None))
        self.assertIn(words, info['stopped_by'])
        self.assertTrue((folder/'SHA256.json').exists())
        self.assertFalse(V.one(folder, CAL, json.loads((HERE/'plan.json').read_text()))['pass'])

    def test_failures_in_a_released_run(self):
        self.each('1')

    def test_failures_in_a_held_run(self):
        self.each('2')

    def each(self, which):
        for fault, words in STOPS.items():
            with self.subTest(fault=fault, run=which):
                info, w = self.play(which, fault)
                self.stopped(info, words, self.folder)
                self.assertFalse(w.running); self.assertEqual([s for s in w.sims if s.status in ('running', 'loading')], [])

    def test_failures_before_the_start(self):
        for fault, words in BEFORE_START.items():
            with self.subTest(fault=fault):
                info, w = self.play('2', fault)
                self.stopped(info, words, self.folder)
                self.assertEqual((w.sent, info['simulation_id']), (0, None))
                if fault == 'already_running':
                    self.assertEqual(w.sims[0].status, 'running', 'someone else\'s simulation was stopped')

    def test_live_mode_never_starts(self):
        info, w = self.play('1', None, 'live')
        self.stopped(info, 'not in simulation mode', self.folder)
        self.assertEqual((w.sent, len(w.sims)), (0, 0))

    def test_commands_disguised_as_reports(self):
        info, w = self.play('2', 'echo_as_sim')
        self.assertEqual(info['status'], 'stopped'); self.assertIsNone(info['verdict'])

    def test_normal_runs_reject_rebroadcast_commands(self):
        for which, want in (('1', 'done'), ('2', 'review')):
            info, _ = self.play(which)
            self.assertEqual((info['status'], info['verdict']), ('finished', want)); self.assertGreater(info['rejected_joint_messages'], 100)
            r = V.one(self.folder, CAL, json.loads((HERE/'plan.json').read_text()))
            self.assertTrue(r['pass'], r['problems'])
            looks = V.rows(self.folder/'looks.jsonl')
            self.assertTrue(all(l['jaw_fault'] == (which == '2') and abs(l['jaw']-.55) < .05 for l in looks))
            self.assertEqual(any(l['jaw_measured'] > .3 for l in looks), which == '1')

    def test_stop_that_fails_is_reported_loudly(self):
        info, _ = self.play('1', 'stop_fails')
        self.assertIs(info['simulation_stopped'], False); self.assertIn('COULD NOT CONFIRM', info['stopped_by'])

    def test_time_limit(self):
        old = R.LIMIT_S['episode']; R.LIMIT_S['episode'] = 45.; self.addCleanup(R.LIMIT_S.__setitem__, 'episode', old)
        info, w = self.play('2'); self.stopped(info, 'time limit', self.folder); self.assertFalse(w.running)

    def test_missing_block_position_blocks_the_claim(self):
        info, _ = self.play('1', 'no_block')
        self.assertIn('block position', info['missing'])
        r = V.one(self.folder, CAL, json.loads((HERE/'plan.json').read_text()))
        self.assertFalse(r['pass']); self.assertIn('no block position from the simulator', r['problems'])

    def test_a_slip_in_the_jaw_does_not_change_the_result(self):
        for which, want, slips in (('1', 'done', 1), ('2', 'review', 2)):
            info, w = self.play(which, 'slips')
            self.assertEqual((info['status'], info['verdict'], w.slips), ('finished', want, slips))
            r = V.one(self.folder, CAL, json.loads((HERE/'plan.json').read_text())); self.assertTrue(r['pass'], r['problems']); self.assertLess(r['grip_mm'], 36)

    def test_slow_pictures_do_not_flip_a_verdict(self):
        for which, want in (('1', 'done'), ('2', 'review')):
            info, _ = self.play(which, 'slow_pictures')
            self.assertIn((info['status'], info['verdict']), (('finished', want), ('stopped', None)))


class Saved(Base):
    """verify.py must notice edited evidence."""
    def edit(self, change, words, which='2', rehash=True):
        folder = self.tmp/f'run_{which}'
        if folder.exists():
            shutil.rmtree(folder)
        shutil.copytree(HERE/'rehearsal'/f'run_{which}', folder)
        change(folder)
        if rehash:                                     # someone who also fixes the hashes
            (folder/'SHA256.json').write_text(json.dumps({f.name: R.sha(f) for f in folder.iterdir() if f.name != 'SHA256.json'}))
        r = V.one(folder, CAL, json.loads((HERE/'plan.json').read_text()))
        self.assertFalse(r['pass'])
        self.assertTrue(any(words in p for p in r['problems']), r['problems'])

    @staticmethod
    def sub(name, a, b):
        def change(folder):
            s = (folder/name).read_text(); assert a in s; (folder/name).write_text(s.replace(a, b))
        return change

    def test_edits(self):
        self.edit(self.sub('run.json', '"verdict": "review"', '"verdict": "done"'), 'a file changed', rehash=False)
        self.edit(self.sub('run.json', '"verdict": "review"', '"verdict": "done"'), 'does not follow')
        self.edit(self.sub('looks.jsonl', '"jaw_fault":true', '"jaw_fault":false'), 'fault flag')
        self.edit(self.sub('joints.jsonl', '"source_type":"sim"', '"source_type":"sim_tele"'), 'not from the simulator')
        self.edit(self.sub('commands.jsonl', '"gripper":-0.12', '"gripper":0.55'), 'open command')
        self.edit(lambda f: (f/'block.jsonl').unlink(), 'no block position')
        self.edit(lambda f: (f/'look_3_side.jpg').write_bytes((f/'look_2_side.jpg').read_bytes()), 'a file changed', rehash=False)
        self.edit(lambda f: (f/'extra.txt').write_text('x'), 'file list', rehash=False)
        self.edit(self.sub('run.json', '"condition": "release"', '"condition": "held"'), 'not in the plan', which='1')

    def test_half_finished_run_is_listed_as_incomplete(self):
        folder = self.tmp/'run_1'; shutil.copytree(HERE/'rehearsal'/'run_1', folder)
        l = (folder/'looks.jsonl').read_text().splitlines(keepends=True); (folder/'looks.jsonl').write_text(''.join(l[:2]))
        r = V.one(folder, CAL, json.loads((HERE/'plan.json').read_text()))
        self.assertFalse(r['pass']); self.assertIsNone(r['verdict']); self.assertIn('the lift was never tested', r['problems'])

    def test_missing_and_repeated_runs_are_listed(self):
        for k in ('1', '2'):
            shutil.copytree(HERE/'rehearsal'/f'run_{k}', self.tmp/f'run_{k}')
        found, good = V.main(self.tmp, CAL)
        self.assertEqual(len(found), 2); self.assertFalse(good)


class Order(Base):
    plan = json.loads((HERE/'plan.json').read_text())

    def put(self, name, **k):
        (self.tmp/name).mkdir(); (self.tmp/name/'run.json').write_text(json.dumps(dict(dict(status='finished', simulation_stopped=True, simulation_id='x', simulation_s=60.), **k)))

    def test_order_budget_and_repeats(self):
        go = lambda *a: R.next_folder(self.plan, self.tmp, *a)
        self.assertEqual(go('trial', False)[0].name, 'trial')
        with self.assertRaisesRegex(R.Abort, 'run trial first'): go('1', False)
        self.put('trial'); self.assertEqual(go('1', False)[1]['condition'], 'release')
        with self.assertRaisesRegex(R.Abort, 'run run_1 first'): go('2', False)
        self.put('run_1')
        with self.assertRaisesRegex(R.Abort, 'never replaced'): go('1', False)
        with self.assertRaisesRegex(R.Abort, 'only for a run that stopped'): go('1', True)
        self.put('run_2', status='stopped'); self.assertEqual(go('2', True)[0].name, 'run_2_repeat')
        self.put('run_3', status='started', simulation_stopped=None, simulation_s=None)
        with self.assertRaisesRegex(R.Abort, 'Check in the browser'): go('4', False)
        self.assertEqual(go('4', False, True)[0].name, 'run_4')
        self.put('run_4', simulation_s=1400.)
        with self.assertRaisesRegex(R.Abort, 'minute total'): go('5', False, True)

    def test_changed_script_is_refused(self):
        with self.assertRaisesRegex(R.Abort, 'changed after the plan'):
            R.check_plan(dict(files={'runner.py': '0'*64}))
        R.check_plan(self.plan)


if __name__ == '__main__':
    unittest.main()
