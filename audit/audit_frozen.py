"""Recompute every headline number from the frozen ledger alone. Stdlib only. Read-only."""
import csv,hashlib,json,collections,statistics as st
from pathlib import Path
P=Path(__file__).resolve().parents[1]; S=P/'catalog/source'
out={}
for f in (S/'catalog_run/ledger.jsonl',P/'harness/engine/catalog_run/ledger.jsonl'):
    h=hashlib.sha256(f.read_bytes()).hexdigest(); assert h.startswith('4a32aae38edf'),f
rows=[json.loads(l) for l in (S/'catalog_run/ledger.jsonl').read_text().splitlines()]
plan=json.loads((S/'catalog_run/plan.json').read_text())
assert [r['case'] for r in rows]==plan['cases'] and plan['seed']==71538011
for f,h in plan['files'].items(): assert hashlib.sha256((S/f).read_bytes()).hexdigest()==h,f
A=lambda r,p:r['arms'][p]
out['table']={p:dict(verified=sum(A(r,p)['verified'] for r in rows),false=sum(A(r,p)['wrong'] for r in rows),
  supported=sum(A(r,p)['supported'] for r in rows),review=sum(A(r,p)['verdict']=='review' for r in rows),
  miss=sum(A(r,p)['verdict']=='miss' for r in rows),mean_s=round(st.mean(A(r,p)['seconds'] for r in rows),4)) for p in ('static','blind','stop_high','return')}
out['groups']=dict(collections.Counter((r['case']['condition']+('/persistent' if r['case']['persistent'] else '/clears')) for r in rows))
back=[r for r in rows if A(r,'return')['supported'] and not A(r,'stop_high')['supported']]
out['support_restored']=dict(n=len(back),still_bonded=sum(A(r,'return')['bond'] for r in back),ids=[r['case']['id'] for r in back])
b,k=[r for r in rows if A(r,'blind')['verified'] and not A(r,'return')['verified']],[r for r in rows if A(r,'return')['verified'] and not A(r,'blind')['verified']]
out['blind_only_verified']=[r['case']['id'] for r in b]; out['return_only_verified']=[r['case']['id'] for r in k]
tb=out['table']['blind']['mean_s'];tr=out['table']['return']['mean_s'];out['time_saved']=[round(tb-tr,4),round(1-tr/tb,3)]
# rejected paths: how does return end, by reason
c=collections.Counter()
for r in rows:
    a=A(r,'return');o=a['observations']
    c[(r['first']['decision'],r['first']['reason'],len(o),a['verdict'],a['seconds'])]+=1
out['return_paths']=[dict(first=k[0],reason=k[1],n_probe_obs=k[2],verdict=k[3],seconds=k[4],n=v) for k,v in sorted(c.items(),key=str)]
out['lift_mm_range']=[round(f(1000*(o[1]['z']-o[0]['z']) for r in rows for o in [A(r,'return')['observations']] if len(o)==2),3) for f in (min,max)]
out['rise_px']=dict(sorted(collections.Counter(o[0]['top']-o[1]['top'] if None not in (o[0]['top'],o[1]['top']) else None for r in rows for o in [A(r,'return')['observations']] if len(o)==2).items(),key=str))
# approval evidence margin
out['rise_px_by_truth']={str(t):dict(sorted(collections.Counter(o[0]['top']-o[1]['top'] for r in rows for o in [A(r,'return')['observations']] if len(o)==2 and None not in (o[0]['top'],o[1]['top']) and A(r,'stop_high')['bond']==t).items())) for t in (False,True)}
out['first_top_unc']=[(r['case']['id'],r['first']['top'],r['first']['reason'],r['case']['persistent'],r['case']['condition']) for r in rows if r['first']['decision']!='done']
# case notes
bad=[]
for n in csv.DictReader((P/'audit/case_notes.csv').open()):
    r=rows[int(n['case_id'])-1];a,f=A(r,'return'),r['first'];o=a['observations'];cs=r['case'];bl=A(r,'blind')
    exp=dict(fault_family=cs['condition'],persistent=cs['persistent'],noisy=cs['noisy'],tau=cs['tau'],break_mm=cs['break_mm'],initial_angle_rad=f['angle'],initial_top_px=f['top'],
      first_decision=f['decision'],first_reason=f['reason'],pre_lift_top_px=o[0]['top'] if o else None,post_lift_top_px=o[1]['top'] if len(o)>1 else None,
      rise_px=o[0]['top']-o[1]['top'] if len(o)>1 else None,blind_verdict=bl['verdict'],blind_verified=bl['verified'],blind_supported=bl['supported'],blind_bond=bl['bond'],blind_seconds=bl['seconds'],
      return_verdict=a['verdict'],return_verified=a['verified'],return_supported=a['supported'],return_bond=a['bond'],return_seconds=a['seconds'])
    for key,v in exp.items():
        s=n[key]; 
        same=(s=='' if v is None else (s==str(v) or (isinstance(v,(int,float)) and not isinstance(v,bool) and abs(float(s)-v)<1e-12)))
        if not same: bad.append((n['case_id'],key,s,v))
out['case_notes_mismatches']=bad
out['noise_tied_to_tau']=sorted({(r['case']['noisy'],r['case']['tau']) for r in rows})
print(json.dumps(out,indent=1))
