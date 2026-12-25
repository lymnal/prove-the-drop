"""Write plan.json: order, rules, limits and script hashes. Refuses once a hosted run exists."""
import json
from pathlib import Path
import runner as R
import verify as V
HERE = Path(__file__).resolve().parent
FILES = ['runner.py', 'verify.py', 'check.py', 'link.py', 'kin.py', 'calibrate.py', 'scene.json', 'motion.json', 'scene/block.urdf', 'scene/tray.urdf',
         '../study/evidence.py', '../study/policies.py', '../study/candidate.json', '../catalog/source/model/CybModSO101.urdf']
ORDER = ['release', 'held', 'held', 'release', 'held', 'release']


def main():
    if R.ROOT.exists():
        raise SystemExit('A hosted run under this plan exists. The plan can no longer change')
    earlier = json.loads((HERE/'evidence'/'trial'/'run.json').read_text())
    plan = dict(
        version=2, spent_s=earlier['simulation_s'],
        earlier=[dict(plan='v1/plan.json', plan_sha256=R.sha(HERE/'v1'/'plan.json'), run='evidence/trial', files_sha256=R.sha(HERE/'evidence'/'trial'/'SHA256.json'),
                      outcome='failed: the block slipped out of the jaw. Joint commands were sent as positions, so the simulator placed the joints instead of driving them')],
        episodes=[dict(id=i, condition=c, expect='done' if c == 'release' else 'review') for i, c in enumerate(ORDER, 1)],
        rules=dict(released=f'verdict done, block height changes under {V.STILL_MM:.0f} mm', held=f'verdict review, block rises at least {V.RISE_MM:.0f} mm',
                   grip=f'block rises at least {V.GRIP_RISE_MM:.0f} mm in the small lift', edge_limit='4 px x (trial px per mm / study px per mm), set once by calibrate.py',
                   count='every started run is listed. One repeat, only after an error'),
        limits=dict(trial_s=R.LIMIT_S['trial'], episode_s=R.LIMIT_S['episode'], total_s=R.TOTAL_S, sdk=R.SDK),
        files={f: R.sha(HERE/f) for f in FILES})
    (HERE/'plan.json').write_text(json.dumps(plan, indent=1)+'\n')
    print('plan.json', R.sha(HERE/'plan.json'))


if __name__ == '__main__':
    main()
