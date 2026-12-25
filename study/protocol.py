"""Freeze the holdout: candidate, thresholds, generator, seeds, metrics, rejection rules and file hashes.

    python protocol.py OUT_DIR        (refuses to overwrite)
"""
import datetime, hashlib, json, platform, sys
from pathlib import Path
import mujoco, numpy
import design, run
HERE = Path(__file__).resolve().parent
FILES = ['evidence.py', 'policies.py', 'bench.py', 'design.py', 'run.py', 'analyze.py', 'candidate.json', 'calibration_B.json', 'calibration_C.json']
N_PRIMARY, N_SECONDARY = 1200, 120

if __name__ == '__main__':
    out = Path(sys.argv[1]); out.mkdir(parents=True)
    configs = dict(candidate=json.loads((HERE/'candidate.json').read_text()),
                   reacq30={}, tall_only=dict(probe_mm=52, probe_s=.8, probe_settle=.4, reacquire=False, ambiguous_gap_px=0))
    cases = design.build('holdout', N_PRIMARY, N_SECONDARY)
    text = dict(
        frozen_at=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), holdout_seed=design.SEEDS['holdout'],
        development_seeds=[design.SEEDS['dev'], design.SEEDS['pilot'], 4242, 777, 90210],
        candidate='Same test as lift_return with four changes. (1) 52 mm lift in the same 1.2 s. (2) One repeat observation if evidence is stale, lost or unreadable. '
                  '(3) A block seen 3-10 px (station B scale) above rest inside the tray footprint is reopened in place before judging, and still needs both later observations to pass. '
                  '(4) The side image must itself change across the lift. No second tug: it added 1 verified release in 480 development states.',
        primary_metric='Verified releases (affirmative verdict, 100 ms physics check passed, no active bond), paired by state, families park + jaw + adhesion.',
        population='The generator in design.py, stratified by layout and family. Not field failure rates.',
        promotion='All gates in analyze.gates() must hold. Any candidate false approval in the primary families blocks promotion. No tuning after opening the holdout.',
        secondary='blind_retry is the fair rival. Families jaw_true, frozen and control, plus ablations reacq30 and tall_only, are descriptive.',
        exclusions='A bond state whose placement failed before injection is excluded for every policy and listed. Errors are listed, never dropped.',
        bootstrap=dict(resamples=10000, unit='state within layout x family', seed=5512),
        versions=dict(python=platform.python_version(), mujoco=mujoco.__version__, numpy=numpy.__version__, platform=platform.platform()))
    plan = dict(protocol=text, configs=configs, policies=[*run.policies({}), *configs], cases=cases,
                files={f: hashlib.sha256((HERE/f).read_bytes()).hexdigest() for f in FILES})
    raw = json.dumps(plan, indent=1)
    (out/'plan.json').write_text(raw)
    (out/'plan.sha256').write_text(hashlib.sha256(raw.encode()).hexdigest()+'  plan.json\n')
    print(text['frozen_at'], len(cases), 'states', (out/'plan.sha256').read_text())
