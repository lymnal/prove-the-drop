"""lift_check with the study's own time limits equals the frozen policy, action by action."""
import json
import sys
import unittest
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent/'study')]
import bench as B
import check as C


class Same(unittest.TestCase):
    def test_same_as_the_frozen_policy(self):
        # Three of every kind, plus six each whose first look was a miss or unclear, so every branch is used.
        cases = {c['id']: c for c in json.loads((HERE.parent/'holdout'/'plan.json').read_text())['cases'] if c['layout'] == 'B'}
        ledger = [json.loads(l) for l in (HERE.parent/'holdout'/'ledger.jsonl').read_text().splitlines()]
        first = lambda v: [r['case']['id'] for r in ledger if r['status'] == 'ok' and r['case']['id'] in cases and r['arms']['static']['verdict'] == v][:6]
        picked, groups = [cases[i] for i in first('miss')+first('review')], {}
        for c in cases.values():
            g = groups.setdefault((c['family'], c['kind']), [])
            if len(g) < 3 and c not in picked:
                g.append(c); picked.append(c)
        station, verdicts = B.Station('B'), {}
        for c in picked:
            t = B.Trial(station, c)
            old, a = t.run('old', lambda f, cal, ctr: B.P.adaptive(f, cal, ctr, C.CONFIG))
            new, b = t.run('new', lambda f, cal, ctr: C.lift_check(f, cal, ctr, C.STUDY.window))
            self.assertEqual(json.dumps(old), json.dumps(new), c['id'])
            verdicts[old['verdict']] = verdicts.get(old['verdict'], 0)+1
        print(f'{len(picked)} cases, {len(groups)} kinds, identical. Verdicts {verdicts}')
        self.assertEqual(set(verdicts), {'done', 'review'})

    def test_study_limits_are_the_study_values(self):
        self.assertEqual((C.STUDY.age, C.STUDY.skew), (.25, .08)); self.assertTrue(C.CONFIG.alive_check); self.assertFalse(C.CONFIG.tug)


if __name__ == '__main__':
    unittest.main()
