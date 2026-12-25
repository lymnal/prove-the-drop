"""A resized block must equal the same block compiled from XML, field by field."""
import re, sys, unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bench2 as X
B, mj = X.B, X.B.mj


def from_xml(block):
    h = [v/1000 for v in X.BLOCKS[block]]; mass = float(X.DENSITY*np.prod(X.BLOCKS[block]))
    a, b = (B.SOURCE/'model'/f'_cmp_{block}{i}.xml' for i in (1, 2))
    try:
        mj.mj_saveLastXML(str(a), B.catalog_arm.model('pads')); t = a.read_text()
        i = t.index('name="block_geom"'); s = t.rindex('<geom', 0, i); e = t.index('/>', i); g = t[s:e]
        g = re.sub(r' size="[^"]*"', ' size="%s"' % ' '.join(map(repr, h)), g); g = re.sub(r' mass="[^"]*"', f' mass="{mass!r}"', g)
        t = t[:s]+g+t[e:]
        t, n = re.subn(r'(<body name="block" pos="\S+ \S+ )[^"]*"', rf'\g<1>{h[2]!r}"', t); assert n == 1
        b.write_text(t); return mj.MjModel.from_xml_path(str(b))
    finally:
        a.unlink(missing_ok=True); b.unlink(missing_ok=True)


class Resize(unittest.TestCase):
    # mesh_* is skipped: hull data differs for any model saved and reloaded, and no mesh belongs to the block.
    def test_matches_compiled_model(self):
        for block in ('small', 'tall'):
            mine, ref, bad, n = X.Station('B', block).model, from_xml(block), {}, 0
            for f in dir(ref):
                x, y = (None, None) if f.startswith(('_', 'mesh_')) else (getattr(mine, f, None), getattr(ref, f, None))
                if isinstance(x, np.ndarray) and x.dtype.kind in 'fiu' and f != 'geom_rgba':
                    n += 1
                    if x.shape != y.shape or (x.size and np.abs(x.astype(float)-y).max() > 1e-6): bad[f] = x.shape == y.shape and float(np.abs(x.astype(float)-y).max())
            self.assertGreater(n, 200); self.assertEqual(bad, {}, block)


if __name__ == '__main__':
    unittest.main()
