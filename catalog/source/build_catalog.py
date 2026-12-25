import base64,json,csv,io,hashlib
from pathlib import Path
from collections import Counter
def b64(data):return base64.b64encode(data).decode()
def collect():
    raw=Path('catalog_run/ledger.jsonl').read_bytes()
    rows=list(map(json.loads,raw.splitlines()))
    plan=json.loads(Path('catalog_run/plan.json').read_text())
    assert len(rows)==240 and [r['case'] for r in rows]==plan['cases']
    for k,h in plan['files'].items():assert hashlib.sha256(Path(k).read_bytes()).hexdigest()==h
    buf=io.StringIO()
    writer=csv.writer(buf)
    writer.writerow('trial condition action verdict supported active_bond physics_pass verified_release false_approval seconds'.split())
    for row in rows:
        a=row['arms']
        assert a['return']['observations']==a['stop_high']['observations']
        assert a['return']['verdict']==a['stop_high']['verdict']
        for k,v in a.items():
            ok=v['physics']['success'] and not v['bond']
            assert (v['verdict']=='done' and not ok)==v['wrong']
            assert (v['verdict']=='done' and ok)==v['verified']
            writer.writerow([row['case']['id'],row['case']['condition'],k,v['verdict'],int(v['supported']),int(v['bond']),int(v['physics']['success']),int(v['verified']),int(v['wrong']),v['seconds']])
    table={}
    for k in rows[0]['arms']:
        a=[r['arms'][k] for r in rows]
        table[k]=[sum(s['verified'] for s in a),sum(s['wrong'] for s in a),sum(s['supported'] for s in a),round(sum(s['seconds'] for s in a)/len(a),2)]
    assert table=={'static':[48,185,144,0.0],'blind':[164,0,164,3.9],'stop_high':[156,0,156,2.04],'return':[156,0,188,2.42]}
    assert sum(r['arms']['return']['supported'] and not r['arms']['stop_high']['supported'] and r['arms']['return']['bond'] for r in rows)==32
    assert sum(r['arms']['return']['verified'] and not r['arms']['blind']['verified'] for r in rows)==0
    return rows,table,buf.getvalue()
if __name__=='__main__':
    rows,table,csvtext=collect()
    clips={}
    images={}
    for name in ['5_return','182_return','182_blind','222_return','222_blind']:
        n,policy=name.split('_')
        r=rows[int(n)-1]
        a=r['arms'][policy]
        ix={}
        for v in ['desk','side']:
            frames=[]
            for i in range(round(a['seconds']*20)+1):
                data=Path('../catalog_shots',f'{name}_{v}_{i}.webp').read_bytes()
                h=hashlib.sha256(data).hexdigest()
                if h not in images:images[h]=b64(data)
                frames.append(h)
            ix[v]=frames
        clips[name]=dict(views=ix,first=r['first'],trial=int(n),policy=policy,a=a)
    for i,px in [(5,0),(182,19),(222,29)]:
        low,high=clips[str(i)+'_return']['a']['observations']
        assert low['top']-high['top']==px
    assert sum(r['arms']['return']['verdict']=='review' for r in rows)==84
    assert all(r['injected']==(r['case']['condition']=='adhesion') for r in rows)
    template=Path('catalog_template.html').read_text()
    data=dict(clips=clips,images=images,table=table,csv=csvtext)
    Path('ProofOfDone_Catalog.html').write_text(template.replace('__STILL__',images[clips['182_return']['views']['side'][42]]).replace('__DATA__',json.dumps(data,separators=(',',':'))))
    Path('catalog_run/results.csv').write_text(csvtext)
