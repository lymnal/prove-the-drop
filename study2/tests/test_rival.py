"""The rival gets the same sensors as the lift test and nothing else, and its verdict follows from them alone."""
import ast, dataclasses, json, pickle, subprocess, sys, tempfile, unittest
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent/'study'/'tests')]
import bench2 as X
import design2, policies as P, rivals as R
from test_boundary import FORBIDDEN

REPLAY = '''
import sys, pickle
sys.modules["mujoco"] = None
sys.path[:0] = sys.argv[2:4]
import rivals as R, policies as P
from evidence import Reader, Calibration, Packet, Frame
d = pickle.load(open(sys.argv[1], "rb"))
for run in d:
    fk = {tuple(j): xyz for j, xyz in run["fk"]}; reader = Reader(Calibration(**run["cal"]), lambda q: fk[tuple(q)], run["target"], run["t0"])
    it = iter(run["packets"]); look = lambda: (lambda p: reader.read(Packet(*[Frame(*f) for f in p[:2]], *p[2:])))(next(it))
    gen = R.partial(look(), reader.cal, None, R.Partial(**run["cfg"])); acts, reply = [], None
    try:
        while True:
            a = gen.send(reply); reply = None
            if type(a) is P.Observe: reply = look()
            else: acts.append(type(a).__name__)
    except StopIteration as s: assert (s.value, acts) == (run["verdict"], run["actions"])
print(len(d), "runs reproduced")
'''


class Rival(unittest.TestCase):
    def test_static_boundary(self):
        for n in ast.walk(ast.parse((HERE/'rivals.py').read_text())):
            if isinstance(n, ast.Import): self.fail('plain import')
            if isinstance(n, ast.ImportFrom): self.assertIn(n.module, ('dataclasses', 'policies'))
            name = n.id if isinstance(n, ast.Name) else n.attr if isinstance(n, ast.Attribute) else n.arg if isinstance(n, ast.arg) else None
            self.assertNotIn(name, FORBIDDEN)

    def test_replay_without_simulator(self):
        cfg = json.loads((HERE/'rival.json').read_text()); rng, runs = np.random.default_rng(778), []
        s = X.Station('D', 'tall')
        for i, fam in enumerate(('park', 'jaw', 'adhesion', 'stretch')):
            c = design2.case(rng, i+1, 'D', 'tall', fam); t = X.Trial(s, c)
            a, _ = t.run('partial', lambda f, k, z: R.partial(f, k, z, R.Partial(**cfg)))
            packs = [v[0] for v in t.cache.values()]; self.assertEqual(len(packs), len(a['readings']))
            fld = lambda fr: (np.asarray(fr.image), fr.t, fr.seq)
            runs.append(dict(cfg=cfg, target=c['target'], t0=t.t_release, cal={k.name: getattr(t.cal, k.name) for k in dataclasses.fields(t.cal)},
                             packets=[(fld(p.desk), fld(p.side), p.jaw, p.joints, p.t_enc, p.now) for p in packs],
                             fk=[(p.joints, tuple(s.tool(p.joints))) for p in packs], verdict=a['verdict'], actions=a['actions']))
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'r.py').write_text(REPLAY); (Path(d)/'p.pkl').write_bytes(pickle.dumps(runs))
            r = subprocess.run([sys.executable, str(Path(d)/'r.py'), str(Path(d)/'p.pkl'), str(HERE), str(HERE.parent/'study')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn('4 runs', r.stdout)

    def test_approval_needs_a_done_reading_from_above(self):
        """Whatever the first reading says, only the reading taken after the lift can approve."""
        class Fake:
            def __init__(self, d, v=True): self.decision, self.valid = d, v
        for first in ('done', 'review', 'miss'):
            for later, want in ((['done'], 'done'), (['miss'], 'miss'), (['review'], 'review')):
                g = R.partial(Fake(first), None, None); acts = [next(g)]; seen = iter(later)
                try:
                    while True: acts.append(g.send(Fake(next(seen)) if type(acts[-1]) is P.Observe else None))
                except StopIteration as s: self.assertEqual(s.value, want)
                self.assertEqual(any(type(a) is P.Lower for a in acts), want != 'done')


if __name__ == '__main__':
    unittest.main()
