"""Recompute every result from saved files only. No simulator, no network, no trust in the saved verdict.

    python verify.py FOLDER          FOLDER holds run_1 ... run_6
"""
import json
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check as C                                      # noqa: E402
import kin                                             # noqa: E402
from link import SIMULATOR, joint_values               # noqa: E402
from runner import P, decode, sha                      # noqa: E402

BLOCK_AGE_S = 2.
STILL_MM, RISE_MM, GRIP_RISE_MM = 3., 40., 20.


def rows(path):
    return [json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []


def replay(looks, folder, cal):
    """Feed the saved pictures and readings to the check again. Returns verdict, and the looks before and after the lift."""
    reader, left, used = C.Reader(cal, kin.arm().tool, 'red_tray', looks[0]['now']-60), list(looks), []

    def read():
        r = left.pop(0); used.append(r)
        f = {v: C.E.Frame(decode((folder/r['pictures'][v]).read_bytes()), r['t'][v], r['look']) for v in ('desk', 'side')}
        return reader.read(C.E.Packet(f['desk'], f['side'], r['jaw'], tuple(r['joints']), r['t_enc'], r['now']))
    policy, reply, at = C.lift_check(read(), cal, cal.centers['red_tray']), None, None
    try:
        while True:
            a = policy.send(reply)
            if type(a) is P.Lift:
                at = len(used)
            if type(a) is P.Observe and not left:
                return None, None                      # the run stopped before the check finished
            reply = read() if type(a) is P.Observe else None
    except StopIteration as stop:
        return stop.value, (used[at-1], used[-1]) if at and len(used) > at else None


def height(block, t):
    """Simulator's own block height, mm, just before time t."""
    seen = [r for r in block if t-BLOCK_AGE_S <= r['rx'] <= t]
    return 1000*seen[-1]['message']['position']['z'] if seen else None


def one(folder, calibration, plan):
    info, problems = json.loads((folder/'run.json').read_text()), []
    out = dict(run=folder.name, condition=info['episode']['condition'], expected=info['episode'].get('expect'), saved=info['verdict'],
               verdict=None, block_mm=None, edge_px=None, grip_mm=None, label=info['label'])
    need = lambda ok, text: ok or problems.append(text)
    listed = folder/'SHA256.json'
    hashes = json.loads(listed.read_text()) if listed.exists() else {}
    need(hashes and set(hashes) == {f.name for f in folder.iterdir()}-{'SHA256.json'}, 'file list differs from SHA256.json')
    need(all((folder/f).exists() and sha(folder/f) == h for f, h in hashes.items()), 'a file changed after the run')
    need(info['episode'] in plan['episodes'], 'episode is not in the plan')
    need(info['status'] == 'finished', f'run did not finish: {info["stopped_by"]}')
    need(info['simulation_stopped'] is True, 'simulation stop not confirmed')
    need(info['calibration'] == sha(calibration), 'different calibration file')
    joints, block, sent, looks = (rows(folder/f'{n}.jsonl') for n in ('joints', 'block', 'commands', 'looks'))
    need(joints and all(r['message'].get('source_type') == SIMULATOR for r in joints), 'joint file is empty or holds rows not from the simulator')
    need(block and all(r['message'].get('source_type') == SIMULATOR for r in block), 'no block position from the simulator')
    judged = [l for l in looks if 'end' not in l['after']]
    if judged and sent and joints:
        verdict, pair = replay(judged, folder, C.load_calibration(calibration))
        out['verdict'] = verdict
        need(verdict == info['verdict'], 'saved verdict does not follow from the saved pictures')
        held = out['condition'] == 'held'
        need(all(l['jaw_fault'] == held for l in judged), 'fault flag does not match the episode')
        need(all(l['jaw'] == l['jaw_measured'] for l in judged if not l['jaw_fault']), 'jaw reading changed without a fault flag')
        for l in looks:                                # every reading used has to exist in the raw simulator messages
            known = {}
            for r in joints:
                if r['rx'] <= l['now']:
                    known.update(joint_values(r['message']))
            need(all(any(abs(v-k) < 1e-9 for k in known.values()) for v in (*l['joints'], l['jaw_measured'])), f'look {l["look"]}: joints not found in the raw reports')
        shut = next((i for i, c in enumerate(sent) if c['sent']['gripper'] < 0), len(sent))
        opened = any(c['sent']['gripper'] > .3 for c in sent[shut:])
        need(opened != held, 'open command does not match the episode')
        if pair:
            a, b = (height(block, l['now']) for l in pair)
            grip = [r['message']['position']['z'] for r in block if r['rx'] < pair[0]['t']['desk']]
            if None not in (a, b) and grip:
                out['block_mm'], out['grip_mm'] = round(b-a, 1), round(1000*(max(grip)-grip[-1]), 1)
                need(out['grip_mm'] >= GRIP_RISE_MM, 'the block was not lifted before the release')
                need(out['block_mm'] >= RISE_MM if held else abs(out['block_mm']) < STILL_MM, 'block motion does not match the episode')
            else:
                problems.append('no block position close to the pictures')
            cal = C.load_calibration(calibration)
            bright = lambda l: C.brighten(decode((folder/l['pictures']['side']).read_bytes()), cal.gain['side'] if cal.gain else 1)
            tops = [C.E.locate(C.E.Image.fromarray(bright(l)), cal.patches['side'], cal.corner['side'])[0] for l in pair]
            if all(tops):
                out['edge_px'] = round(tops[0]['top']-tops[1]['top'], 1)
        else:
            problems.append('the lift was never tested')
    else:
        problems.append('nothing to judge')
    out['complete'], out['problems'] = not problems, problems
    out['pass'] = not problems and out['verdict'] == out['expected']
    return out


def main(root, calibration=None):
    root = Path(root); calibration = Path(calibration or HERE/'calibration_hosted.json')
    plan = json.loads((HERE/'plan.json').read_text())
    found = [one(f, calibration, plan) for f in sorted(root.glob('run_*')) if (f/'run.json').exists()]
    print(f'{"run":14}{"case":10}{"expected":10}{"verdict":10}{"block mm":>9}{"edge px":>9}  result')
    for r in found:
        text = 'pass' if r['pass'] else '; '.join(r['problems']) or 'WRONG VERDICT'
        print(f'{r["run"]:14}{r["condition"]:10}{str(r["expected"]):10}{str(r["verdict"]):10}{str(r["block_mm"]):>9}{str(r["edge_px"]):>9}  {text}')
    done = {r['run'] for r in found}
    absent = [f'run_{e["id"]}' for e in plan['episodes'] if f'run_{e["id"]}' not in done]
    if absent:
        print('Not run:', ', '.join(absent))
    good = sum(r['pass'] for r in found)
    print(f'{good} of {len(plan["episodes"])} planned episodes passed; {len(found)} runs started.', 'Label: '+' / '.join(sorted({r['label'] for r in found})))
    return found, good == len(plan['episodes']) == len(found)


if __name__ == '__main__':
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    raise SystemExit(0 if main(*sys.argv[1:])[1] else 1)
