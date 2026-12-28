"""Export original JPEGs and verify six clean + six deliberately frozen offline replays."""
import base64
import copy
import json
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
HOST=ROOT/'hosted'
sys.path.insert(0,str(HOST))
import verify as v


def load():
    calpath=HOST/'calibration_hosted.json'
    cal=v.C.load_calibration(calpath)
    plan=json.loads((HOST/'plan.json').read_text())
    for file, expected in plan['files'].items():
        if v.sha(HOST/file)!=expected:
            raise ValueError('Hosted dependency mismatch: '+file)
    result=[]
    for ep in plan['episodes']:
        folder=HOST/'evidence_v2'/('run_'+str(ep['id']))
        info=json.loads((folder/'run.json').read_text())
        if info['plan']!=v.sha(HOST/'plan.json') or info['episode']!=ep:
            raise ValueError('Plan or episode differs from '+folder.name)
        scored=v.one(folder,calpath,plan)
        if not scored['pass'] or scored['condition']!=ep['condition']:
            raise ValueError('Recorded evidence mismatch '+folder.name)
        looks=v.rows(folder/'looks.jsonl')
        used=[l for l in looks if 'end' not in l['after']]
        if used[1]['after']!=['Open'] or used[2]['after']!=['Lift']:
            raise ValueError('Unexpected command sequence')
        low,high,end=used[1],used[2],looks[-1]
        first=used[0]
        reader=v.C.Reader(cal,v.kin.arm().tool,'red_tray',first['now']-60)
        frames=[v.C.E.Frame(v.decode((folder/first['pictures'][view]).read_bytes()),first['t'][view],first['look'])
                for view in ('desk','side')]
        initial=reader.read(v.C.E.Packet(*frames,first['jaw'],tuple(first['joints']),first['t_enc'],first['now']))
        if initial.decision!='done' or initial.camera!='done':
            raise ValueError('Initial approval mismatch')
        if end['after']!=(['Lower','end'] if scored['verdict']=='review' else ['end']):
            raise ValueError('Recovery mismatch')
        # Keep advancing receipt times, commanded trajectory and encoders intact.
        # Only the two camera feeds stop updating after the arm starts lifting.
        frozen=copy.deepcopy(used)
        for record in frozen[2:]:
            record['pictures']=dict(low['pictures'])
        simulated, _=v.replay(frozen,folder,cal)
        if simulated!='review':
            raise ValueError('Frozen cameras were not referred in '+folder.name)
        frames=[]
        for look in [low,high,end]:
            frames.append({view:'data:image/jpeg;base64,'+base64.b64encode((folder/filename).read_bytes()).decode()
                           for view,filename in look['pictures'].items()})
        z=v.rows(folder/'block.jsonl')
        rise=round(v.height(z,high['now'])-v.height(z,low['now']),1)
        if abs(rise-scored['block_mm'])>.5:
            raise ValueError('Retry differed from first post-lift observation')
        result.append(dict(id=ep['id'],before=initial.camera,after=scored['verdict'],frozen=simulated,
                           mm=abs(scored['block_mm']),frames=frames,low=low['look'],high=high['look'],end=end['look']))
    return result


if __name__=='__main__':
    records=load()
    for row in records:
        print(row['id'],row['after'],row['mm'],row['frozen'])
    if len(records)!=6 or sum(r['after']=='done' for r in records)!=3:
        raise SystemExit(1)
    print('6 original verdicts verified. 6 additional frozen-camera replays sent to review.')
    if '--export' in sys.argv:
        (ROOT/'logs').mkdir(exist_ok=True)
        (ROOT/'logs'/'frames.json').write_text(json.dumps(records,separators=(',',':')))
