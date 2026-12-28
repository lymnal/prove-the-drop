"""Standard-library check of recorded comparisons. No decisions use scoring labels."""
import hashlib
import json
from pathlib import Path
from .gate import Evidence,verify_release

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
ARMS=('jaw','photo','one','probe52')

def check(ok,why):
    if not ok:
        raise ValueError(why)

def get(name):
    return json.loads((HERE/name).read_text())

def lines(path):
    return [json.loads(s) for s in path.read_text().splitlines()]

def verify_replay():
    rows=get('replay.json')
    check([r['id'] for r in rows]==list(range(1,7)),'Missing replay')
    for r in rows:
        rid=r['id']
        packet=lines(ROOT/f'hosted/evidence_v2/run_{rid}/looks.jsonl')[1]
        correct=rid in (1,4,6)
        for field,src in [('supplied','jaw'),('measured','jaw_measured')]:
            check(r[field]==packet[src], 'Changed jaw record')
        check((abs(r['measured']-.55)<=.05)==r['honest_open']==correct,'Jaw comparison')
        check((abs(r['supplied']-.55)<=.05)==r['reported_open']==True,'Supplied jaw')
        check(r['before']=='done' and (r['after']=='done')==correct,'Single look differs')
        check(r['desk_only']==r['side_only']==correct,'Camera ablation differs')
        check(set(r['tests'])=={'clean','desk','side','both','missing','late','no travel','local window'},'Fault coverage')
        for name,item in r['tests'].items():
            d=verify_release(Evidence(**item['features']),window_s=1.8 if name=='local window' else 45)
            check(d.reason==item['reason'] and d.verdict==item['verdict'],'Replay changed')
            check((d.verdict=='done')==(name=='clean' and correct),'Unexpected approval')
    return [{k:v for k,v in r.items() if k!='tests'} for r in rows]

def verify_row(row,names):
    check(set(row['arms'])==set(names),'Missing policy')
    for name,x in row['arms'].items():
        done=x['verdict']=='done'
        check(x['verdict'] in ('done','miss','review'),'Unexpected verdict')
        check(x['verified']==(done and x['released']) and x['wrong']==(done and not x['released']),'Score mismatch')
        check(not (x['bond'] and x['released']) and (not x['refused'] or x['verdict']=='review'),'Invalid outcome')
        if name=='jaw':
            check((row['jaw_rad'] is not None and abs(row['jaw_rad']-.55)<=.05)==done,'Unaltered jaw mismatch')
        if name.startswith('probe') or name=='settled':
            if 'evidence' in x:
                distance=52 if name=='settled' else int(name[-2:])
                d=verify_release(Evidence(**x['evidence']),window_s=1.8 if distance==52 else 2.15,target_mm=distance)
                check(d.verdict==x['verdict'],'Release gate differs')
            else:
                check(x['verdict']=='review','Approval without evidence')

def aggregate(rows,names):
    result={'n':len(rows)}
    for name in names:
        xs=[r['arms'][name] for r in rows]
        result[name]={k:sum(bool(x[k]) for x in xs) for k in ('wrong','verified','released','refused','supported')}
        result[name].update(review=sum(x['verdict']=='review' for x in xs),
                            miss=sum(x['verdict']=='miss' for x in xs),
                            seconds=round(sum(x['seconds'] for x in xs)/len(xs),4),
                            errors=[r['id'] for r in rows if r['arms'][name]['wrong']] if name in ('probe52','one','settled') else [])
    return result

def check_series(result,plan_file,ledger_file,prefix,targets,reference):
    dwell_plan=get(plan_file)
    for path,digest in dwell_plan['files'].items():
        check(hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,'Changed input '+path)
    rows=lines(HERE/ledger_file)
    check([r['id'] for r in rows]==list(range(1,1135)),'Check dwell rows')
    names=('one','probe52','settled')
    for i,r in enumerate(rows):
        verify_row(r,names)
        cell,j=divmod(i,126)
        key='primary' if j<112 else 'stuck' if j<122 else 'stretch'
        family='park' if j<32 else 'frozen' if key=='stuck' else 'adhesion'
        check((r['layout'],r['block'],r['group'],r['family'])==('BCD'[cell//3],('std','small','tall')[cell%3],key,family),'Dwell group mismatch')
    for name,group in [('main','primary'),('frozen','stuck'),('stretch','stretch')]:
        subset=[r for r in rows if r['group']==group]
        stats=aggregate(subset,names)
        for field in ('wrong','verified'):
            pairs=[(r['arms']['probe52'][field],r['arms']['settled'][field]) for r in subset]
            stats[field+'_pairs']={'fast_only':pairs.count((True,False)), 'slow_only':pairs.count((False,True)),
                                   'both':pairs.count((True,True)), 'neither':pairs.count((False,False))}
        result[prefix+name]=stats
    t=result[prefix+'main']
    a,b=t['probe52'],t['settled']
    result[targets]=dict(zero=b['wrong']==0,verified=100*(t[reference]['verified']-b['verified'])<=t['n'],
                                   time=b['seconds']-a['seconds']<=.25,frozen=result[prefix+'frozen']['settled']['review']==90)


def evaluate():
    result={'hosted':verify_replay()}
    for pilot in (True,False):
        plan=get('plan.json' if pilot else 'protocol.json')
        for path,digest in plan['files'].items():
            check(hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,'Changed input '+path)
        rows=lines(HERE/('cases.jsonl' if pilot else 'results.jsonl'))
        count=216 if pilot else 1098
        check([r['id'] for r in rows]==list(range(1,count+1)),'Missing or repeated case')
        groups={'main':[],'frozen':[]}
        if pilot:
            groups['stretch']=[]
        names=ARMS+('probe80',) if pilot else ARMS
        for i,r in enumerate(rows):
            verify_row(r,names)
            if pilot:
                case=plan['cases'][i]
                check(case['id']==r['id'] and case['sensor']['jaw_sigma']==0,'Pilot setup')
                k=case['set']
                key={'primary':'main','stretch':'stretch','stuck':'frozen'}[k]
            else:
                cell,j=divmod(i,122)
                family='park' if j<32 else 'adhesion' if j<112 else 'frozen'
                check((r['layout'],r['block'],r['family'])==('BCD'[cell//3],('std','small','tall')[cell%3],family),'Unexpected cell')
                key='frozen' if j>=112 else 'main'
            groups[key].append(r)
        if pilot:
            result['examples']=[rows[i-1] for i in (1,7,18)]
        for name,group in groups.items():
            result[('pilot_' if pilot else '')+name]=aggregate(group,names)
    m,f=result['main'],result['frozen']
    g=m['probe52']
    result['targets']={'false_approvals':g['wrong']==0 and g['wrong']<min(m['jaw']['wrong'],m['photo']['wrong']),
                       'verified':100*(m['one']['verified']-g['verified'])<=m['n'],
                       'frozen':f['probe52']['review']==f['n']}
    check_series(result,'settle-plan.json','settle.jsonl','dwell_','settle_targets','probe52')
    check_series(result,'public-plan.json','public-results.jsonl','public_','public_targets','one')
    incident=get('incident.json')
    check(incident['probe52']['wrong'] and not incident['settled']['wrong'],'Incident changed')
    check(incident['probe52']['physics']['max_m_s']>.01>incident['settled']['physics']['max_m_s'],'Speed mismatch')
    return result

def audit():
    value=evaluate()
    check(get('summary.json')==value,'Changed summary')
    print('6 jaw comparisons, 48 replay conditions and 3,582 local states checked.')
    for k in ('main','frozen','pilot_stretch','dwell_main','dwell_frozen','dwell_stretch','public_main','public_frozen','public_stretch'):
        t=value[k]
        print(k,t['n'],'cases. Verified / false / review by policy')
        for name in (('one','probe52','settled') if k.startswith(('dwell','public')) else ARMS):
            a=t[name]
            print(' ',name,a['verified'],a['wrong'],a['review'])
    print('Targets',value['targets'],value['settle_targets'])
    print('Public repeat criteria',value['public_targets'])
    return value
