"""Reconstruct the first follow-up's single false approval. The retest on this case is diagnostic."""
import json
import sys
from . import experiment as ex
from . import confirm
from .settle import with_dwell

def incident():
    c=confirm.design()[786]
    saved=json.loads((ex.HERE/'results.jsonl').read_text().splitlines()[786])
    if saved['id']!=c['id'] or not saved['arms']['probe52']['wrong']:
        raise ValueError('Case 787 differs')
    t=ex.SensorTrial(ex.bench2.Station(c['layout'],c['block']),c)
    report={}
    for name in ('probe52','settled'):
        t.desks=[]
        e={}
        policy=ex.probe(t.desks,e,52)
        if name=='settled':
            policy=with_dwell(policy)
        stats,_=t.run(name,policy,cache=False)
        if name=='probe52' and any((e if k=='evidence' else stats[k])!=v for k,v in saved['arms'][name].items()):
            raise ValueError('Original outcome changed')
        report[name]=stats
    return report

if __name__=='__main__':
    value=incident()
    path=ex.HERE/'incident.json'
    if '--write' in sys.argv:
        path.write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n')
    if value!=json.loads(path.read_text()):
        raise ValueError('Incident did not reproduce')
    for k,v in value.items():
        print(k,v['wrong'],v['physics']['max_m_s'],v['seconds'])
