"""Replay known sensor faults on six stored scenes. No actuation, no physics rerun."""
from pathlib import Path
from PIL import Image
from release_check import Evidence,Encoder
from sdk_frame import CapturedVideoFrame
from recovery import plan
import numpy as np
import json

def audit(folder):
    rows=[]
    for r in map(json.loads,(folder/'trials.jsonl').read_text().splitlines()):
        q=r['scenario']
        tag=f"{q['suite']}_{q['id']}_1_"
        if q['suite']=='shift' or not (folder/(tag+'desk.png')).exists():continue
        for fault in ['stale_encoder','mismatched_encoder','occluded_desk','desk_shift','stale_desk','missing_encoder','lost_side']:
            e=Evidence(calibrated=True)
            req=e.request(q['target'],1000)
            def read(view):
                raw=np.array(Image.open(folder/(tag+view+'.png')))
                if view=='desk':
                    if fault=='occluded_desk':raw[210:415,215:550]=0
                    if fault=='desk_shift':raw[:,40:]=raw[:,:-40].copy()
                t=.95 if view=='desk' and fault=='stale_desk' else 1.5
                return e.ingest(view,CapturedVideoFrame(raw,t+10,t,1))
            desk=read('desk')
            sides=[] if fault=='lost_side' else [read('side')]
            angle=r['steps'][0]['angle_rad']
            jaw=Encoder('other' if fault=='mismatched_encoder' else req.nonce,1,
                        1100 if fault=='stale_encoder' else 1500,angle)
            if fault=='missing_encoder':jaw=None
            result=e.decide(req,desk,sides,jaw,1500)
            action=plan(result,angle,q['target'])
            rows.append(dict(case=tag,fault=fault,decision=result['decision'],reason=result['reason'],action=action))
    return rows

if __name__=='__main__':
    from collections import Counter
    rows=audit(Path('evidence'))
    print(Counter((r['fault'],r['decision'],bool(r['action'])) for r in rows))
    Path('faults.json').write_text(json.dumps(rows,indent=2))
