"""Builds the entry video from the hosted recordings. Silent, captions burned in, 1920 x 1080.

    ../.venv/bin/python make_video.py [out.mp4]          full video plus .srt
    ../.venv/bin/python make_video.py still 12.5 a.png   one frame

Needs the hosted evidence and the exported scene, which are not in the public repository.
"""
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE), str(HERE.parent/'study')) if p not in sys.path]
from footage import Replay, rows                       # noqa: E402

W, H, FPS = 1920, 1080, 30
BG, CARD, INK, SOFT, LINE = '#0f161d', '#18222c', '#f4f7f9', '#a9b7c3', '#2c3a47'
GOOD, WARN, BAD, BLUE = '#46c98b', '#ffb84d', '#ff7a6b', '#4d8dff'
EV = HERE/'evidence_v2'
CROP = (40, 46, 370, 266)                              # the part of the 640 x 426 side view that matters
REAL, REPLAY = 'Cyberwave hosted simulation · original picture', 'Replay redrawn from the recorded hosted positions · half speed'


@lru_cache(None)
def font(size, weight='regular'):
    return ImageFont.truetype('/System/Library/Fonts/HelveticaNeue.ttc', size, index=dict(regular=0, bold=1, medium=10)[weight])


def text(d, xy, s, size, fill=INK, weight='regular', anchor='la', width=None, gap=1.28):
    f, lines = font(size, weight), []
    for para in s.split('\n'):
        line = ''
        for w in para.split(' '):
            t = f'{line} {w}'.strip()
            if width and d.textlength(t, font=f) > width and line:
                lines.append(line); line = w
            else:
                line = t
        lines.append(line)
    for i, l in enumerate(lines):
        d.text((xy[0], xy[1]+i*size*gap), l, font=f, fill=fill, anchor=anchor)
    return xy[1]+len(lines)*size*gap


@lru_cache(None)
def picture(run, look, view='side', size=(900, 600), crop=CROP, root=EV):
    im = Image.open(root/run/f'look_{look}_{view}.jpg').convert('RGB')
    return (im.crop(crop) if crop else im).resize(size, Image.Resampling.LANCZOS)


class Motion:
    """Replay frames for one run between two looks, drawn once at full panel size."""
    def __init__(self, run, start, end, step, view='side', size=(900, 600), crop=CROP):
        k = size[0]/(crop[2]-crop[0]) if crop else size[0]/640; full = (round(640*k), round(426*k)); r = Replay(EV/run, full)
        first = next(c['tx'] for c in r.sent if c['tx'] > start(r)); self.z0 = r.block_z(first-.3); self.frames, self.z = [], []
        for t in np.arange(first-.15, end(r), step):
            im = Image.fromarray(r.frame(t, view)); self.z.append(1000*(r.block_z(t)-self.z0))
            self.frames.append(im.crop([round(c*k) for c in crop]).resize(size) if crop else im)
        r.r.close()

    def at(self, i):
        i = min(max(int(i), 0), len(self.frames)-1); return self.frames[i], self.z[i]


def ease(x):
    x = min(max(x, 0.), 1.); return x*x*(3-2*x)


def canvas(head, sub=None):
    im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
    text(d, (50, 62), head, 66, weight='bold')
    if sub:
        text(d, (50, 146), sub, 36, SOFT)
    return im, d


def tag(d, x, y, s):
    f = font(23, 'medium'); w = d.textlength(s, font=f); d.rounded_rectangle((x, y, x+w+28, y+40), 8, fill='#000000'); d.text((x+14, y+20), s, font=f, fill='#dfe7ed', anchor='lm')


def chip(d, x, y, s, color, w=None, size=34, filled=False):
    f = font(size, 'bold'); w = w or d.textlength(s, font=f)+48; h = size+30
    d.rounded_rectangle((x, y, x+w, y+h), h/2, fill=color if filled else None, outline=color, width=3)
    d.text((x+w/2, y+h/2), s, font=f, fill=BG if filled else color, anchor='mm'); return x+w


def pair(im, d, left, right, label, y=216):
    for x, p in ((50, left), (970, right)):
        im.paste(p, (x, y)); d.rectangle((x-1, y-1, x+900, y+600), outline=LINE, width=2)
    if label:
        for x in (50, 970): tag(d, x+14, y+546, label)


# ---- scenes: each takes seconds since its start -------------------------------------------------------
def hook(t):
    im, d = canvas('Did the robot actually let go?', 'Two runs, at the moment the robot reports that it has let go.')
    pair(im, d, picture('run_1', 2), picture('run_2', 2), REAL)
    for x in (50, 970):
        if t > 1.2: e = chip(d, x, 846, 'Jaw reports: open', SOFT)
        if t > 2.4: chip(d, e+20, 846, 'Camera check: done', GOOD)
    if t > 4.2: text(d, (W/2, 984), 'One of these blocks is still in the robot’s jaw.', 50, weight='bold', anchor='ma')
    return im


def lift(t):
    im, d = canvas('So it lifts 52 mm and looks again.', 'Same action in both runs. The cameras stay still.')
    a, b = M['up1'], M['up2']; n = len(a.frames)/FPS; i = (t-.8)*FPS; (p, za), (q, zb) = a.at(i), b.at(i); k = ease((t-.8-n-.3)/.6)
    if k >= 1: za, zb = RUNS[0]['mm'], RUNS[1]['mm']
    if k > 0:
        p, q = Image.blend(p, picture('run_1', 3), k), Image.blend(q, picture('run_2', 3), k)
    pair(im, d, p, q, REAL if k > .5 else REPLAY)
    for x, z in ((50, za), (970, zb)):
        text(d, (x, 848), 'Block has risen', 34, SOFT); text(d, (x+262, 830), f'{abs(z) if abs(z) < .05 else z:.1f} mm', 60, weight='bold')
    if k >= 1: text(d, (W/2, 984), 'One stayed in the tray. The other came along.', 50, weight='bold', anchor='ma')
    return im


def verdict(t):
    im, d = canvas('The lift gives the answer.', 'If the block follows, the arm puts it back and asks a person to check.')
    q, _ = M['down2'].at((t-1.6)*FPS); pair(im, d, picture('run_1', 3), q if t > 1.6 else picture('run_2', 3), None)
    tag(d, 64, 762, REAL); tag(d, 984, 762, REPLAY if t > 1.6 else REAL)
    if t > .4:
        chip(d, 50, 846, 'Done', GOOD, 900, 44, True); chip(d, 970, 846, 'Not released: ask a person', WARN, 900, 44, True)
    if t > 3.4: text(d, (W/2, 984), 'The tray stays underneath the whole time.', 44, SOFT, anchor='ma')
    return im


def six(t):
    im, d = canvas('Six runs on Cyberwave. Six right answers.', 'Original Cyberwave pictures from the top of the lift. The numbers show how far each block rose.')
    for n in range(6):
        if t < .5+.35*n: continue
        r = RUNS[n]; x, y = 50+(n % 3)*617, 216+(n//3)*368; held = r['condition'] == 'held'; p = picture(f'run_{n+1}', 3, size=(586, 290), crop=(40, 82, 400, 260))
        im.paste(p, (x, y)); d.rectangle((x-1, y-1, x+586, y+290), outline=LINE, width=2)
        text(d, (x, y+304), f'Run {n+1}', 30, weight='bold'); text(d, (x+100, y+304), 'Asked a person' if held else 'Done', 30, WARN if held else GOOD, 'bold')
        text(d, (x+586, y+304), f"{abs(r['mm']):.1f} mm", 30, INK, anchor='ra')
    if t > 3.4: text(d, (W/2, 962), 'Before the lift, the camera check said “done” all six times. It was wrong three times.', 42, weight='bold', anchor='ma')
    if t > 5: text(d, (W/2, 1024), 'The three held runs are a scripted fault: we withheld the open command and faked the “jaw open” reading.', 28, SOFT, anchor='ma')
    return im


def how(t):
    im, d = canvas('It runs through the Cyberwave Python SDK.')
    p, _ = M['whole'].at(t*FPS); im.paste(p, (50, 170)); d.rectangle((49, 169, 990, 796), outline=LINE, width=2); tag(d, 64, 740, 'Replay of run 2 from its recorded positions · 5x speed')
    y = 176
    for i, (a, b) in enumerate((('Scene', 'Cyberwave’s SO-101 arm, a tray, a block and two cameras, built in a Cyberwave workspace.'), ('Commands', 'Joint targets. The simulator’s own motors do the lifting.'),
                                ('Feedback', 'Measured joints about 19 times a second, plus pictures from both cameras.'), ('Fair test', 'The check never sees the simulator’s block position. We use that only to score it.'),
                                ('Record', 'Each run saves its simulation ID, commands, readings, pictures and file hashes.'))):
        if t < .3+.9*i: break
        text(d, (1050, y), a, 34, BLUE, 'bold'); y = text(d, (1050, y+46), b, 32, width=800)+30
    if t > 5.2: text(d, (50, 950), 'Order, limits and pass rules were frozen before the first scored run. All six count.', 38, weight='bold')
    return im


def bench(t):
    im, d = canvas('Before that: 1,200 test states on our own machine.', 'Local MuJoCo simulation, new starting states, rules frozen first.')
    text(d, (50, 236), 'Attached blocks wrongly approved', 38, weight='bold'); k = ease((t-.5)/1.2)
    for i, (n, v, c) in enumerate((('Trust the first check', 696, BAD), ('Our first 30 mm lift', 3, BAD), ('52 mm lift test', 0, GOOD))):
        y = 306+i*92; text(d, (50, y+12), n, 34); w = 1180*v/696*k
        if v: d.rounded_rectangle((480, y, 480+max(w, 4), y+60), 4, fill=c)
        text(d, (480+(max(w, 4) if v else 0)+18, y+8), f'{round(v*k)}', 42, weight='bold')
    if t > 2.6:
        d.line((50, 612, 1870, 612), fill=LINE, width=2); text(d, (50, 642), 'Where rivals matched or beat it', 38, weight='bold')
        for i, (a, b) in enumerate((('Backing away', 'It ties on verified releases, 824 to 819. But it left 103 fewer blocks on the tray.'),
                                    ('A simpler lift', 'With only one look, it beat ours 751 to 731 in a second test of 1,080 states.'),
                                    ('Stretchy bonds', 'Past about 50 mm of stretch, a bond still fools the lift.'))):
            if t > 2.6+1.1*i: text(d, (50, 716+i*72), a, 34, WARN, 'bold'); text(d, (360, 716+i*72), b, 34)
    if t > 6.4: text(d, (50, 966), 'Lifting while the tray is still underneath is the idea that held up.', 42, weight='bold')
    return im


def failed(t):
    im, d = canvas('Our first hosted trial failed.', 'It stays on the record. So does the second trial, where the block slipped 6 mm in the jaw but held.')
    p = Image.open(HERE/'evidence'/'trial'/'look_2_side.jpg').convert('RGB').crop((60, 60, 420, 330)).resize((960, 720), Image.Resampling.LANCZOS)
    im.paste(p, (50, 220)); d.rectangle((49, 219, 1010, 940), outline=LINE, width=2); tag(d, 64, 886, REAL)
    y = 236
    for i, (a, b) in enumerate((('What happened', 'The block slipped out of the jaw, and the arm knocked it off the tray.'),
                                ('Why', 'We sent joint positions, so the simulator moved the joints straight there without using the motors.'),
                                ('Fix', 'Send joint targets instead. The script now stops early if the motors aren’t driving the arm.'))):
        if t > .5+1.5*i: text(d, (1070, y), a, 34, BLUE, 'bold'); y = text(d, (1070, y+48), b, 36, width=770)+44
    return im


def end(t):
    im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
    text(d, (W/2, 300), 'Prove the Drop', 120, weight='bold', anchor='ma'); text(d, (W/2, 460), 'Don’t trust “open”. Lift and look.', 58, GOOD, 'medium', anchor='ma')
    text(d, (W/2, 640), 'Simulation only, no real robot. Scripted faults. The six hosted runs share one scene\nand one starting position, so they are not a success rate.', 34, SOFT, anchor='ma')
    text(d, (W/2, 800), 'Ethan Sam · Cyberwave Builders · Simulation Track', 36, anchor='ma')
    return im


SCENES = [(hook, 8., 'Did the robot actually let go? Both runs report an open jaw, and the camera check says done. One block is still in the jaw.'),
          (lift, 10., 'So it lifts 52 mm and looks again. One block stayed in the tray. The other came along.'),
          (verdict, 6.5, 'The lift gives the answer. If the block follows, the arm puts it back and asks a person to check.'),
          (six, 9.5, 'Six runs on Cyberwave, six right answers. Before the lift, the camera check was wrong three times. The held runs are a scripted fault.'),
          (how, 11., 'It runs through the Cyberwave Python SDK. The check never sees the simulator’s block position. Rules were frozen before the first scored run.'),
          (bench, 13., 'In 1,200 local test states, trusting the first check wrongly approved 696 attached blocks. The 52 mm lift test approved none. A simpler one-look lift beat ours in a second test.'),
          (failed, 7.5, 'Our first hosted trial failed: the block slipped out of the jaw. We found the cause, fixed it and kept it on the record.'),
          (end, 5., 'Prove the Drop. Do not trust open. Lift and look. Simulation only, scripted faults, no real robot.')]
M, RUNS = {}, []


def load():
    look = lambda n: (lambda r: r.looks[n-1]['now']); half = .5/FPS
    M.update(up1=Motion('run_1', look(2), lambda r: r.looks[2]['t']['desk'], half), up2=Motion('run_2', look(2), lambda r: r.looks[2]['t']['desk'], half),
             down2=Motion('run_2', look(4), lambda r: r.looks[4]['t']['desk'], half), whole=Motion('run_2', lambda r: 0, look(5), 5/FPS, 'desk', (940, 626), None))
    n = min(len(M['up1'].frames), len(M['up2'].frames), int(4.6*FPS))
    for k in ('up1', 'up2'): M[k].frames, M[k].z = M[k].frames[:n], M[k].z[:n]
    import verify
    plan = json.loads((HERE/'plan.json').read_text())
    for i in range(1, 7):
        r = verify.one(EV/f'run_{i}', HERE/'calibration_hosted.json', plan); assert r['pass'], r
        RUNS.append(dict(condition=r['condition'], mm=r['block_mm'], verdict=r['verdict']))


def at(t):
    for f, s, _ in SCENES:
        if t < s: return f(t)
        t -= s
    return SCENES[-1][0](SCENES[-1][1])


def main(out):
    load(); total = sum(s for _, s, _ in SCENES); n = round(total*FPS)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-map_metadata', '-1', str(out)], stdin=subprocess.PIPE)
    with ThreadPoolExecutor(6) as ex:
        for k in range(0, n, 60):
            for b in ex.map(lambda i: at(i/FPS).tobytes(), range(k, min(k+60, n))): p.stdin.write(b)
    p.stdin.close()
    if p.wait(): raise SystemExit('ffmpeg failed')
    stamp = lambda s: f'{int(s//3600):02}:{int(s//60%60):02}:{int(s%60):02},{round(s%1*1000):03}'; t, srt = 0., []
    for i, (_, s, c) in enumerate(SCENES, 1):
        srt.append(f'{i}\n{stamp(t)} --> {stamp(t+s)}\n{c}\n'); t += s
    Path(out).with_suffix('.srt').write_text('\n'.join(srt)); print(out, total, 's')


if __name__ == '__main__':
    if sys.argv[1:2] == ['still']:
        load(); Path(sys.argv[3]).parent.mkdir(exist_ok=True); at(float(sys.argv[2])).save(sys.argv[3])
    else:
        main(Path(sys.argv[1] if len(sys.argv) > 1 else HERE.parent/'demo'/'ProveTheDrop.mp4').resolve())
