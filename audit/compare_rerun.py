"""Field-by-field comparison of the fresh full rerun with the frozen ledger."""
import json,hashlib,collections,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
A=R/'catalog/source/catalog_run';B=R/'catalog/source/rerun'
def load(p):return [json.loads(l) for l in (p/'ledger.jsonl').read_text().splitlines()]
def flat(x,p=''):
    if isinstance(x,dict):
        for k,v in x.items():yield from flat(v,p+'/'+k)
    elif isinstance(x,list):
        for i,v in enumerate(x):yield from flat(v,p+'/'+str(i))
    else:yield p,x
a,b=load(A),load(B);assert len(a)==len(b)==240
n=same=0;num=collections.defaultdict(float);cat=collections.Counter();missing=0
for x,y in zip(a,b):
    fx,fy=dict(flat(x)),dict(flat(y))
    missing+=len(fx.keys()^fy.keys())
    for k in fx.keys()&fy.keys():
        n+=1
        if fx[k]==fy[k] and type(fx[k])==type(fy[k]):same+=1
        elif type(fx[k]) is float and type(fy[k]) is float:num[k.split('/')[-1]]=max(num[k.split('/')[-1]],abs(fx[k]-fy[k]))
        else:cat[k]+=1
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
out=dict(fields=n,identical=same,missing_or_extra=missing,max_numeric_difference=dict(num),categorical_differences=dict(cat),
 byte_identical_ledger=sha(A/'ledger.jsonl')==sha(B/'ledger.jsonl'),frozen_sha=sha(A/'ledger.jsonl'),rerun_sha=sha(B/'ledger.jsonl'),
 **{f+'_equal':json.loads((A/f).read_text())==json.loads((B/f).read_text()) for f in ('plan.json','summary.json','checks.json')})
print(json.dumps(out,indent=1))
