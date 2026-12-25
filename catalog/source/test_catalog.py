import json,tempfile,unittest,base64,io
from pathlib import Path
from PIL import Image
import build_catalog, fetch_catalog

class Catalog(unittest.TestCase):
    def test_wrong_source(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'bad'
            f.write_bytes(b'<robot/>')
            with self.assertRaises(ValueError):
                fetch_catalog.install(source=f,dest=Path(d)/'URDF')
            self.assertFalse((Path(d)/'URDF').exists())
    def test_counts(self):
        rows,t,csv=build_catalog.collect()
        self.assertEqual(len(csv.splitlines()),961)
        self.assertEqual(t['return'],[156,0,188,2.42])
        self.assertEqual(len({r['case']['id'] for r in rows}),240)
        for r in rows:
            self.assertFalse(r['arms']['stop_high']['supported'] and not r['arms']['return']['supported'])
            if r['injected']:self.assertTrue(r['before_injection']['success'])
            for a in r['arms'].values():
                self.assertEqual(a['supported'],a['physics']['min_floor_N']>.001)
    def test_replay(self):
        page=Path('ProofOfDone_Catalog.html').read_text()
        d=json.loads(page.split('type="application/json">')[1].split('</script>')[0])
        rows,t,csv=build_catalog.collect()
        self.assertEqual(d['csv'],csv)
        self.assertEqual(d['table'],t)
        for clip in d['clips'].values():
            r=rows[clip['trial']-1]
            self.assertEqual(clip['a'],r['arms'][clip['policy']])
            self.assertEqual(clip['first'],r['first'])
            for view,frames in clip['views'].items():
                self.assertEqual(len(frames),1+round(clip['a']['seconds']*20))
                for key in set(frames):
                    with Image.open(io.BytesIO(base64.b64decode(d['images'][key]))) as im:
                        im.load()
                        self.assertEqual(im.size,(720,432 if view=='side' else 480))
