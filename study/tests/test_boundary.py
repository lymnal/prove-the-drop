"""The policy code cannot reach the simulator, the case record or later frames."""
import ast
import dataclasses
import json
import pickle
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

ALLOWED = {'policies.py': {'dataclasses', 'math'}, 'evidence.py': {'dataclasses', 'math', 'typing', 'numpy', 'PIL'}}
FORBIDDEN = {'mujoco', 'mj', 'eq_active', 'qpos', 'qvel', 'xpos', 'contact', 'bond', 'tau', 'persistent', 'break_mm', 'family', 'condition',
             'injected', 'seed', 'case', 'case_id', 'trial', 'physics', 'env', 'station', 'score', 'open', 'eval', 'exec', '__import__', 'globals', 'getattr'}


class Static(unittest.TestCase):
    def test_imports_and_names(self):
        for f, ok in ALLOWED.items():
            tree = ast.parse((HERE/f).read_text())
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):
                    self.assertLessEqual({a.name.split('.')[0] for a in n.names}, ok, f)
                if isinstance(n, ast.ImportFrom):
                    self.assertIn(n.module.split('.')[0], ok, f)
                name = n.id if isinstance(n, ast.Name) else n.attr if isinstance(n, ast.Attribute) else n.arg if isinstance(n, ast.arg) else None
                self.assertNotIn(name, FORBIDDEN, f'{f}:{getattr(n, "lineno", 0)}')

    def test_packet_fields_are_only_sensors(self):
        from evidence import Packet, Frame, Reading
        self.assertEqual([f.name for f in dataclasses.fields(Packet)], ['desk', 'side', 'jaw', 'joints', 't_enc', 'now'])
        self.assertEqual([f.name for f in dataclasses.fields(Frame)], ['image', 't', 'seq'])
        self.assertEqual({f.name for f in dataclasses.fields(Reading)},
                         {'t', 'camera', 'decision', 'reason', 'jaw', 'xyz', 'top', 'gap', 'contained', 'valid', 'alive'})


REPLAY = '''
import sys, pickle
sys.modules["mujoco"] = None          # any import of the simulator now fails
sys.path.insert(0, sys.argv[2])
import policies as P
from evidence import Reader, Calibration
d = pickle.load(open(sys.argv[1], "rb"))
for run in d:
    fk = {tuple(j): xyz for j, xyz in run["fk"]}
    reader = Reader(Calibration(**run["cal"]), lambda q: fk[tuple(q)], run["target"], run["t0"])
    packets = iter(run["packets"]); acts = []
    from evidence import Packet, Frame
    def look():
        p = next(packets)
        return reader.read(Packet(*[Frame(*f) for f in p[:2]], *p[2:]))
    f = P.adaptive if run["cfg"] else getattr(P, run["name"])
    args = (P.Config(**run["cfg"]),) if run["cfg"] else ()
    gen = f(look(), reader.cal, run["center"], *args); reply = None
    try:
        while True:
            a = gen.send(reply); reply = None
            if type(a) is P.Observe: reply = look()
            else: acts.append(type(a).__name__)
    except StopIteration as s: verdict = s.value
    assert (verdict, acts) == (run["verdict"], run["actions"]), (run["name"], verdict, acts, run["verdict"], run["actions"])
assert "bench" not in sys.modules
print(len(d), "runs reproduced")
'''


class Runtime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import bench as B, design, policies as P
        cls.B, cls.P = B, P
        cls.cfg = json.loads((HERE/'candidate.json').read_text())
        rng = np.random.default_rng(777)
        cls.station = B.Station('C')
        cls.trials = []
        for i, fam in enumerate(('park', 'jaw', 'adhesion', 'adhesion', 'frozen', 'jaw_true')):
            c = design.case(rng, i+1, 'C', fam)
            cls.trials.append(c)

    def policies(self):
        P = self.P
        return {**{k: (f, None) for k, f in P.BASELINES.items()},
                'candidate': (lambda a, b, c: P.adaptive(a, b, c, P.Config(**self.cfg)), self.cfg)}

    def test_replay_without_simulator(self):
        """Verdicts and actions follow from the logged packets alone, in a process that cannot import MuJoCo."""
        B, runs = self.B, []
        for c in self.trials:
            t = B.Trial(self.station, c)
            for name, (f, cfg) in self.policies().items():
                t.cache.clear()
                a, _ = t.run(name, f)
                packs = [v[0] for v in t.cache.values()]
                self.assertEqual(len(packs), len(a['readings']))
                for p in packs:
                    for fr in (p.desk, p.side):
                        self.assertLessEqual(fr.t, p.now)            # nothing from the future
                fld = lambda fr: (np.asarray(fr.image), fr.t, fr.seq)
                runs.append(dict(name=name, cfg=cfg, target=c['target'], t0=t.t_release, center=tuple(self.station.nominal[c['target']]),
                                 cal={k.name: getattr(t.cal, k.name) for k in dataclasses.fields(t.cal)},
                                 packets=[(fld(p.desk), fld(p.side), p.jaw, p.joints, p.t_enc, p.now) for p in packs],
                                 fk=[(p.joints, tuple(self.station.tool(p.joints))) for p in packs], verdict=a['verdict'], actions=a['actions']))
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'r.py').write_text(REPLAY); (Path(d)/'p.pkl').write_bytes(pickle.dumps(runs))
            r = subprocess.run([sys.executable, str(Path(d)/'r.py'), str(Path(d)/'p.pkl'), str(HERE)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('42 runs', r.stdout)

    def test_only_reading_calibration_center_are_passed(self):
        from evidence import Reading, Calibration
        seen = []
        def spy(first, cal, center):
            seen.append((type(first), type(cal), center))
            return first.decision
            yield
        self.B.Trial(self.station, self.trials[0]).run('spy', spy)
        self.assertEqual(seen, [(Reading, Calibration, tuple(self.station.nominal[self.trials[0]['target']]))])

    def test_cache_and_order_do_not_matter(self):
        t = self.B.Trial(self.station, self.trials[2]); pol = self.policies()
        a = {n: t.run(n, f)[0] for n, (f, _) in pol.items()}
        b = {n: t.run(n, f, cache=False)[0] for n, (f, _) in reversed(pol.items())}
        self.assertEqual(a, b)

    def test_unknown_action_is_refused(self):
        def rogue(first, cal, center):
            yield 'open_and_leave'
        with self.assertRaises(TypeError):
            self.B.Trial(self.station, self.trials[0]).run('rogue', rogue)


if __name__ == '__main__':
    unittest.main()
