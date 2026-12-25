"""Arm math, camera math and object files agree with the simulator."""
import json, sys, unittest
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent/'study')]
from PIL import Image
import bench as B
import kin
from evidence import _measure


class Scene(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s, cls.arm, cls.spec = B.Station('B'), kin.arm(), kin.scene()

    def test_arm_math_matches_the_simulator(self):
        rng = np.random.default_rng(1)
        lo, hi = np.array([self.s.model.joint(n).range for n in kin.NAMES[:5]]).T
        for _ in range(200):
            q = rng.uniform(lo, hi)
            np.testing.assert_allclose(self.arm.tool(q), self.s.tool(q), atol=1e-5)

    def test_poses_reach_the_right_heights(self):
        m = json.loads((HERE/'motion.json').read_text()); z = lambda n: self.arm.tool(m['poses'][n])[2]
        self.assertAlmostEqual(1000*(z('test')-z('grasp')), 52, delta=1)
        self.assertAlmostEqual(1000*(z('small')-z('grasp')), 40, delta=1)

    def test_camera_math_matches_the_renderer(self):
        d = B.mj.MjData(self.s.model); q = d.joint('block_free').qpos
        self.s.model.geom('block_geom').rgba[:] = [.11, .42, .97, 1]
        for z in (.021, .073):
            q[:] = [.204, -.095, z, 1, 0, 0, 0]; B.mj.mj_forward(self.s.model, d)
            for v in ('desk', 'side'):
                seen = _measure(Image.fromarray(self.s.cam.shot(d, v)))
                x, y = kin.project(self.spec['cameras'][v], [.204, -.095, z])
                self.assertAlmostEqual(seen[1], x, delta=4)
                if v == 'desk':
                    self.assertAlmostEqual(seen[2], y, delta=6)
                else:               # the tray wall hides the lower half, so compare the top edge the check uses
                    self.assertAlmostEqual(seen[5], kin.top_edge(self.spec, z), delta=3)

    def test_object_files_match_the_table(self):
        for f, n, mass in (('block', 1, .028), ('tray', 5, .2)):
            m = B.mj.MjModel.from_xml_path(str(HERE/'scene'/f'{f}.urdf'))
            top = max(m.geom_pos[i][2]+m.geom_size[i][2] for i in range(m.ngeom))
            self.assertAlmostEqual(top, .015 if f == 'block' else .028, places=6)
            self.assertIn(m.ngeom, (n, 2*n))
        np.testing.assert_allclose(2*B.mj.MjModel.from_xml_path(str(HERE/'scene'/'block.urdf')).geom_size[0], self.spec['block']['size_m'])


if __name__ == '__main__':
    unittest.main()
