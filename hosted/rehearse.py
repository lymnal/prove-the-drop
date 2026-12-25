"""The whole hosted plan, played locally: trial, calibration, six episodes, check. No network, no account.

    ../.venv/bin/python rehearse.py [FOLDER]
    ../.venv/bin/python rehearse.py --export study|mujoco     the scene Cyberwave exported, with that picture style
"""
import json
import shutil
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE/'tests')]
import calibrate                                       # noqa: E402
import runner as R                                     # noqa: E402
import stand_in as S                                   # noqa: E402
import verify                                          # noqa: E402

LABEL = 'local rehearsal: public arm model, stand-in Cyberwave client'


def play(which, root, calibration=None, fault=None, mode='simulation', s=None, label=LABEL):
    w = S.World(fault, s)
    episode = dict(id='trial', condition='trial') if which == 'trial' else json.loads((HERE/'plan.json').read_text())['episodes'][int(which)-1]
    folder = Path(root)/('trial' if which == 'trial' else f'run_{which}')
    info = R.Run(S.Cyberwave(w, mode), S.IDS, episode, folder, w, label, calibration, sdk='stand-in').go()
    return info, w


def main(root, s=None, label=LABEL):
    root = Path(root)
    if root.exists():
        if not (root/'trial'/'run.json').exists() or label not in (root/'trial'/'run.json').read_text():
            raise SystemExit(f'{root} is not an earlier rehearsal')
        shutil.rmtree(root)
    info, _ = play('trial', root, s=s, label=label)
    print('trial', info['status'], info['stopped_by'] or '', info['simulation_s'], 's')
    cal = root/'calibration.json'
    calibrate.main(root/'trial', cal)
    for k in '123456':
        info, _ = play(k, root, cal, s=s, label=label)
        print(k, info['episode']['condition'], info['status'], info['verdict'], info['stopped_by'] or '', info['simulation_s'], 's')
    return verify.main(root, cal)[1]


if __name__ == '__main__':
    if sys.argv[1:2] == ['--export']:
        import exported
        style = sys.argv[2]; s = exported.station(style=style)
        ok = main(HERE/f'rehearsal_export_{style}', s, f'local rehearsal: scene exported by Cyberwave, {exported.VIEWS[style]}, stand-in Cyberwave client')
    else:
        ok = main(sys.argv[1] if len(sys.argv) > 1 else HERE/'rehearsal')
    raise SystemExit(0 if ok else 1)
