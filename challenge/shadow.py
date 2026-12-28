"""Offline only. Test a prospective two-frame decision on logged Cyberwave packets.

This never commands an arm, replaces the hosted controller, or estimates how
fast a new motion would be. The original hosted timestamps and joints stay put.
"""
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parents[1]
HOST=ROOT/'hosted'
sys.path.insert(0,str(HOST))
import verify as v


def decide(low, high, center, max_interval):
    if not v.P.over_tray(low,center) or not high.valid or high.decision!='done':
        return 'review'
    rise=v.P.moved_mm(low,high)
    if rise is None or not (47 <= rise <= 57) or not 0 < high.t-low.t <= max_interval:
        return 'review'
    return 'done' if v.P.alive(low,high) else 'review'


def decode(folder, metadata, cal, fault):
    reader=v.C.Reader(cal,v.kin.arm().tool,'red_tray',metadata[0]['now']-60)
    out=[]
    for idx,look in enumerate(metadata):
        frames=[]
        for view in ['desk','side']:
            source=metadata[0] if idx and fault in ('both',view) else look
            age=6 if idx and fault=='late' else 0
            t=look['t'][view]-age
            frame=v.C.E.Frame(v.decode((folder/source['pictures'][view]).read_bytes()),t,look['look'])
            frames.append(None if idx and fault=='missing' else frame)
        joints=metadata[0]['joints'] if fault=='no travel' else look['joints']
        out.append(reader.read(v.C.E.Packet(*frames,look['jaw'],tuple(joints),look['t_enc'],look['now'])))
    return out


def evaluate():
    cal=v.C.load_calibration(HOST/'calibration_hosted.json')
    center=cal.centers['red_tray']
    faults=('clean','both','side','desk','late','missing','no travel','local window')
    answers={f:[] for f in faults}
    for i in range(1,7):
        folder=HOST/'evidence_v2'/f'run_{i}'
        looks=v.rows(folder/'looks.jsonl')
        if looks[1]['after']!=['Open'] or looks[2]['after']!=['Lift']:
            raise ValueError('Unexpected order')
        for fault in faults:
            a,b=decode(folder,looks[1:3],cal,fault)
            window=1.8 if fault=='local window' else v.C.HOSTED.window
            if decide(a,b,center,window)=='done':
                answers[fault].append(i)
    return answers


if __name__=='__main__':
    actual=evaluate()
    for k,ids in actual.items():
        print(k.ljust(14),'approved',ids)
    if actual['clean']!=[1,4,6] or any(actual[k] for k in ('side','both','late','missing','no travel','local window')):
        raise SystemExit('Unexpected replay outcome')
    if any(i not in [1,4,6] for i in actual['desk']):
        raise SystemExit('Desk-only fault admitted a false approval')
    print('48 offline comparisons from six original runs. No new robot actions.')
