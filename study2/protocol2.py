"""Freeze the second holdout: settings, questions, generator, seed and file hashes. Refuses to overwrite.

    python protocol2.py OUT_DIR
"""
import datetime, hashlib, json, platform, sys
from pathlib import Path
import bench2, design2, mujoco, numpy
ROOT = bench2.HERE.parent
FILES = [f'study/{f}' for f in ('evidence.py', 'policies.py', 'bench.py', 'design.py', 'analyze.py', 'analyze_logspace.py', 'candidate.json', 'calibration_B.json', 'calibration_C.json')] \
    + [f'study2/{f}' for f in ('rivals.py', 'bench2.py', 'design2.py', 'run2.py', 'analyze2.py', 'rival.json')] \
    + [f'study2/calibration_{bench2.cal_name(*c)}.json' for c in bench2.CELLS if bench2.cal_name(*c) not in 'BC']
PER_CELL, STRETCH_PER_CELL, STUCK_PER_CELL = 120, 40, 10

if __name__ == '__main__':
    dry = '--dry' in sys.argv           # small pipeline check on the pilot seed
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); assert not (out/'plan.json').exists(), 'already frozen'
    rival = json.loads((bench2.HERE/'rival.json').read_text())
    configs = dict(candidate=['lift', json.loads((bench2.FROZEN/'candidate.json').read_text())], partial=['partial', rival], partial_stay=['partial', dict(rival, lower=False)])
    text = dict(
        frozen_at=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), holdout_seed=design2.SEEDS['holdout2'],
        why='The first study never tested a rival that retreats only partway and stays over the tray, a new block size or a third layout.',
        candidate='Unchanged from the first study. Not tuned on any new layout or block.',
        rival='Partial retreat, tuned with the rule in tune_rival.py on the development states the lift test was tuned on. partial_stay is the same without lowering back.',
        population='3 layouts x 3 blocks, equal cells. Primary: 30% nothing wrong, 20% hand never opened, 50% scripted bond (stretch up to 44 mm), as in the first study. '
                   'Stretch: separate bond states of 44 to 99 mm. Stuck: 90 bond states whose side camera is stuck before the first look, '
                   'chosen knowing it favours the lift test, so descriptive only.',
        known_before_freezing='On the 480 old development states the rival verified 340 and the lift test 332, with equal support and the rival 0.43 s faster. A 90-state dry run on the pilot seed gave 59 and 57.',
        questions=['Q1: does the lift test beat a partial retreat? Verified, supported, false approvals and time, paired by state. Wording is fixed in analyze2.verdict.',
                   'Q2: does the gain over the original test hold in every layout and with every block? 95% interval above zero in each.',
                   'Q3: how many false approvals does the lift test make in the primary states?'],
        commitment='Every answer is reported whichever way it falls. No tuning after this file exists.',
        exclusions='A bond state whose placement failed before injection is excluded for every policy and listed. Errors are listed, never dropped.',
        bootstrap=dict(resamples=10000, unit='state within layout x block x family', seed=5512),
        versions=dict(python=platform.python_version(), mujoco=mujoco.__version__, numpy=numpy.__version__, platform=platform.platform()))
    plan = dict(protocol=text, configs=configs, policies=['static', 'blind', 'blind_retry', 'lift_return', *configs],
                cases=design2.build('pilot2', 10, 1, 1) if dry else design2.build('holdout2', PER_CELL, STRETCH_PER_CELL, STUCK_PER_CELL), files={f: hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in FILES})
    raw = json.dumps(plan, indent=1); (out/'plan.json').write_text(raw)
    (out/'plan.sha256').write_text(hashlib.sha256(raw.encode()).hexdigest()+'  plan.json\n'); print(text['frozen_at'], len(plan['cases']), 'states', (out/'plan.sha256').read_text())
