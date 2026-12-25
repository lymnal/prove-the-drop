import json, subprocess, unittest, sys, tempfile, zipfile
from pathlib import Path
import pod
class Checks(unittest.TestCase):
    def test_evidence(self):
        summaries=json.loads((pod.ENGINE/'catalog_run/summary.json').read_text())
        for g in pod.GROUPS:
            data=pod.compare(g)
            self.assertFalse(data['hosted'])
            for arm,v in data['methods'].items():
                target=summaries[g][arm]
                self.assertEqual([v[k] for k in ('verified','false_approvals','supported','reviews','mean_seconds')],
                                 [target[k] for k in ('verified','wrong','supported','reviews','mean_s')])
        self.assertEqual(pod.compare()['blind_only_verified'],[53,79,81,91,218,220,222,224])
    def test_clips(self):
        self.assertEqual(pod.trial(182)['probe']['block_rise_px'],19)
        self.assertTrue(pod.trial(222)['outcomes']['blind']['verified'])
        self.assertTrue(pod.trial(5)['outcomes']['return']['verified'])
        for i in (True,'5',0,-1,241):
            with self.assertRaises(ValueError):pod.trial(i)
    def test_inbox(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.zip'
            with self.assertRaises(ValueError):pod.inspect_zip(p)
            def pack(xml,extra=None):
                with zipfile.ZipFile(p,'w') as z:
                    z.writestr('mujoco_scene.xml',xml)
                    if extra:z.writestr(extra,b'test')
            xml='<mujoco><worldbody><body><freejoint/></body><camera/></worldbody></mujoco>'
            pack(xml)
            a=pod.inspect_zip(p)
            self.assertFalse(a['arm_only_candidate'])
            self.assertEqual((a['free_bodies'],a['cameras']),(1,1))
            pack(xml,'../escape')
            with self.assertRaises(ValueError):pod.inspect_zip(p)
            pack(xml.replace('<body>','<body><include file="part.xml"/>'))
            with self.assertRaises(ValueError):pod.inspect_zip(p)
    def test_stdio(self):
        msgs=[('initialize',dict(protocolVersion='2025-11-25',capabilities={},clientInfo=dict(name='test',version='1'))),
              ('notifications/initialized',{}),('tools/list',{}),('tools/call',dict(name='pod_trial',arguments={'case':182})),
              ('tools/call',dict(name='pod_compare')),('tools/call',dict(name='pod_inspect_scene',arguments={'path':'invalid'})),
              ('tools/call',dict(name='pod_inspect_scene')),('tools/call',dict(name='pod_run_robot')),('ping',{})]
        stream=''.join(json.dumps(dict(jsonrpc='2.0',method=m,params=p,**({} if m.startswith('notifications') else dict(id=i))))+'\n' for i,(m,p) in enumerate(msgs))
        proc=subprocess.run([sys.executable,str(pod.ROOT/'agent_tools.py')],input=stream,text=True,capture_output=True,check=True,timeout=10)
        out={item['id']:item for item in map(json.loads,proc.stdout.splitlines())}
        self.assertEqual(len(out),8)
        self.assertEqual(len(out[2]['result']['tools']),3)
        self.assertEqual(json.loads(out[3]['result']['content'][0]['text'])['case'],182)
        self.assertEqual(json.loads(out[4]['result']['content'][0]['text'])['cases'],240)
        self.assertIn('error',out[5])
        self.assertEqual(out[6]['result']['isError'],not pod.SCENE.is_file())
        self.assertIn('error',out[7])
        self.assertEqual(out[8]['result'],{})
if __name__=='__main__':unittest.main()
