import json,statistics
rows=list(map(json.loads,open('additional.jsonl')))
out={}
for s,n in [('holdout',256),('fresh',400)]:
    q=[r for r in rows if r['suite']==s]
    if not q:continue
    assert [r['id'] for r in q]==list(range(1,n+1))
    out[s]={}
    for k in q[0]['arms']:
        a=[r['arms'][k] for r in q]
        d=out[s][k]={j:sum(b[j] for b in a) for j in ['false_done','approved_attached','verified','placed','harmed']}
        d.update(reviews=sum(b['decision']=='review' for b in a),mean=round(statistics.mean(b['seconds'] for b in a),4))
    print(s,out[s])
if len(rows)==656:open('additional.json','w').write(json.dumps(out,indent=2))
