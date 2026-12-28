"""Recompute each hosted comparison from JPEGs and logged sensor packets. No connection."""
from dataclasses import asdict
from pathlib import Path
import sys
import json
from PIL import Image
from .adapters import ROOT, from_packets

HOST=ROOT/'hosted'
sys.path.insert(0,str(HOST))
import verify as v

FAULTS=('clean','desk','side','both','missing','late','no travel','local window')

def packets(folder, looks, fault):
    frames=[]
    for idx,r in enumerate(looks):
        views=[]
        for view in ('desk','side'):
            ref=looks[0] if idx and fault in (view,'both') else r
            im=v.decode((folder/ref['pictures'][view]).read_bytes())
            ts=r['t'][view]-(6 if idx and fault=='late' else 0)
            views.append(None if idx and fault=='missing' else v.C.E.Frame(im,ts,r['look']))
        joints=looks[0]['joints'] if fault=='no travel' else r['joints']
        frames.append(v.C.E.Packet(*views,r['jaw'],tuple(joints),r['t_enc'],r['now']))
    return frames

def single_view(p, view, cal):
    # Geometry only, on the clean saved frame. No encoder or other camera.
    t='red_tray'
    im=Image.fromarray(v.C.brighten(getattr(p,view).image,(cal.gain or {}).get(view,1)))
    d,_=v.C.E.locate(im,cal.patches[view],cal.corner[view])
    if not d:
        return False
    if view=='desk':
        x,y=cal.desk[t]
        return bool(abs(d['x']-x)<=35 and abs(d['y']-y)<=29)
    return bool(abs(d['x']-cal.side[t])<=51 and abs(cal.top[t]-d['top'])<=3*cal.scale
                and abs(d['bottom']-cal.bottom[t])<=3*cal.scale)

def replay():
    cal=v.C.load_calibration(HOST/'calibration_hosted.json')
    out=[]
    for i in range(1,7):
        folder=HOST/'evidence_v2'/f'run_{i}'
        looks=v.rows(folder/'looks.jsonl')[1:3]
        if [r['after'] for r in looks]!=[['Open'],['Lift']]:
            raise ValueError('Log order changed')
        def reader():
            return v.C.Reader(cal,v.kin.arm().tool,'red_tray',looks[0]['now']-60)
        r=looks[0]
        row=dict(id=i, measured=r['jaw_measured'], supplied=r['jaw'],
                 honest_open=v.C.E.is_open(r['jaw_measured']), reported_open=v.C.E.is_open(r['jaw']),
                 tests={})
        for fault in FAULTS:
            low,high=packets(folder,looks,fault)
            if fault=='clean':
                row['before']=reader().read(low).decision
                row['after']=reader().read(high).decision
                for view in ('desk','side'):
                    row[view+'_only']=single_view(high,view,cal)
            window=1.8 if fault=='local window' else v.C.HOSTED.window
            data,result=from_packets(reader(),low,high,cal.centers['red_tray'],window_s=window)
            row['tests'][fault]=dict(features=asdict(data),**asdict(result))
        out.append(row)
    return out

if __name__=='__main__':
    output=replay()
    path=ROOT/'proof/replay.json'
    text=json.dumps(output,allow_nan=False,sort_keys=True,indent=2)+'\n'
    if '--write' in sys.argv:
        path.write_text(text)
    elif path.read_text()!=text:
        raise SystemExit('Recorded features changed')
    for name in ('honest_open','reported_open','before','after','desk_only','side_only'):
        print(name,[r['id'] for r in output if r[name] in ('done',True)])
    for fault in FAULTS:
        print(fault,[r['id'] for r in output if r['tests'][fault]['verdict']=='done'])
