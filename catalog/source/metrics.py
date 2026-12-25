import json,sys,csv
from collections import Counter
from pathlib import Path
def counts(rows):
    scored=[r for r in rows if r['steps']]
    first=[r['steps'][0] for r in scored]
    retries=[r for r in scored if r['steps'][0]['action']]
    stats=dict(attempts=len(rows),aborted=sum('abort' in r for r in rows),scored=len(first),
               failed=sum(not s['truth']['success'] for s in first),placed=sum(s['truth']['success'] for s in first))
    for method in ('camera','encoder','combined'):
        d=Counter((s['truth']['success'],s['decisions'][method]) for s in first)
        stats[method]=dict(false_done=d[False,'done'],caught=d[False,'miss'],failed_review=d[False,'review'],
                           accepted=d[True,'done'],false_miss=d[True,'miss'],placed_review=d[True,'review'])
    for name in ('open','pickup','other_tray'):
        subset=[r for r in retries if r['steps'][0]['action']['action']==name]
        stats[name]=dict(attempted=len(subset),unnecessary=sum(r['steps'][0]['truth']['success'] for r in subset),
            recovered=sum(len(r['steps'])==2 and not r['steps'][0]['truth']['success'] and r['steps'][1]['truth']['success'] for r in subset),
            verified=sum(len(r['steps'])==2 and not r['steps'][0]['truth']['success'] and r['steps'][1]['truth']['success'] and r['steps'][1]['decisions']['combined']=='done' for r in subset))
    stats['final_false_done']=sum(r['steps'][-1]['decisions']['combined']=='done' and not r['steps'][-1]['truth']['success'] for r in scored)
    stats['final_placed']=sum(r['steps'][-1]['truth']['success'] and 'abort' not in r for r in scored)
    return stats
def report(folder):
    rows=[json.loads(l) for l in (folder/'trials.jsonl').read_text().splitlines()]
    assert [r['scenario'] for r in rows]==json.loads((folder/'design.json').read_text())
    summary={}
    for suite in ('original','height','shift','standard','all'):
        group=[r for r in rows if r['scenario']['suite']==suite or suite=='all' or (suite=='standard' and r['scenario']['suite']!='shift')]
        summary[suite]=counts(group)
        summary[suite]['by_condition']={k:counts([r for r in group if r['scenario']['kind']==k]) for k in sorted(set(r['scenario']['kind'] for r in group))}
    (folder/'metrics.json').write_text(json.dumps(summary,indent=2))
    with (folder/'trials.csv').open('w') as fp:
        w=csv.writer(fp)
        w.writerow(['suite','id','condition','target','step','status','success','camera','encoder','combined','angle_rad','action','reason'])
        for r in rows:
            q=r['scenario']
            for i,s in enumerate(r['steps'] or [None],1):
                w.writerow([q['suite'],q['id'],q['kind'],q['target'],i,r.get('abort','ok')]+([s['truth']['success'],*[s['decisions'][m] for m in ['camera','encoder','combined']],s['angle_rad'],(s['action'] or {}).get('action',''),s['result']['reason']] if s else ['']*7))
    return summary
if __name__=='__main__':
    for k,d in report(Path(sys.argv[1])).items():
        if k in ('standard','shift'):
            d.pop('by_condition')
            print(k,d)
