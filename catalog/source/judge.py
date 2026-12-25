"""No server, credentials or network required. Generate a report with the same arm from a trusted Cyberwave export."""
import argparse, json, hashlib, os, re, tempfile, datetime, base64, io, zipfile, webbrowser
from pathlib import Path
from xml.etree import ElementTree as ET
from uuid import UUID
HERE=Path(__file__).resolve().parent
def detect(archive):
    with zipfile.ZipFile(archive) as z:
        files=z.infolist()
        if len(files)>4096 or sum(f.file_size for f in files)>512*1024**2:raise ValueError('Scene too large')
        if len({x.filename for x in files})!=len(files):raise ValueError('Duplicate asset')
        if 'mujoco_scene.xml' not in z.namelist():raise ValueError('Expected an arm-only scene with mujoco_scene.xml at the ZIP root')
        if z.getinfo('mujoco_scene.xml').file_size>8*1024**2:raise ValueError('Unexpected model size')
        xml=z.read('mujoco_scene.xml')
        if b'<!DOCTYPE' in xml or b'<!ENTITY' in xml:raise ValueError('Unsupported XML declarations')
        root=ET.fromstring(xml)
        if root.find('.//extension') is not None or root.find('.//plugin') is not None:raise ValueError('No plugins supported')
        ids=set()
        for j in root.findall('.//worldbody//joint'):
            m=re.fullmatch(r'([0-9a-f]{32})__shoulder_pan',j.get('name',''))
            if m:ids.add(str(UUID(m[1])))
        if len(ids)!=1:raise ValueError('Expected exactly one exported SO-101 with a UUID joint prefix')
        return ids.pop()
def report(output,archive=None,ids=(5,182,222)):
    import transfer as b
    import camera,recovery,hard_failures
    from PIL import Image
    from station import assemble
    b.ex.validate()
    output=Path(output)
    output.mkdir(mode=0o700,exist_ok=False,parents=True)
    origin=dict(source='Local reference SO-101',hosted_execution=False,authenticated_origin=False,engine='MuJoCo '+b.mj.__version__)
    old=camera.sidecam
    original_height=hard_failures.LOW_Z
    centers=recovery.CENTERS.copy()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            if archive:
                import shutil
                raw=folder/'scene.zip'
                shutil.copyfile(archive,raw)
                arm=detect(raw)
                sha=hashlib.sha256(raw.read_bytes()).hexdigest()
                (folder/'export.json').write_text(json.dumps(dict(arm_id=arm,sha256=sha)))
                origin.update(source='User-supplied arm export + local station',sha256=sha)
                m=assemble(folder,folder)
            else:m=assemble()
            cam=b.ex.Cameras(m)
            ref=list(map(json.loads,(HERE/'station_b/ledger.jsonl').read_text().splitlines()))
            cards=[]
            results=[]
            for i in ids:
                row=ref[i-1]
                r=row['case']
                e,first=b.state(m,cam,r)
                actions={}
                for policy in b.POLICIES:
                    trace=[]
                    a=b.play(e,cam,r,first,policy,trace)
                    actions[policy]=a
                    if not archive and (a!=row['arms'][policy] or first!=row['first']):raise ValueError(f'Replay mismatch at trial {i}')
                    if policy not in ('blind','return'):continue
                    pictures=''
                    for label,idx in [('Initial',0),('At 2.1 s',min(len(trace)-1,420)),('Final',len(trace)-1)]:
                        d=b.mj.MjData(m)
                        d.qpos[:]=trace[idx]
                        b.mj.mj_forward(m,d)
                        raw=io.BytesIO()
                        Image.fromarray(cam.render(d,'desk')).save(raw,'PNG')
                        pictures+=f'<div><img alt="{label} desk view" src="data:image/png;base64,'+base64.b64encode(raw.getvalue()).decode()+'">'+label+'</div>'
                    title='Blind retreat' if policy=='blind' else 'Check and lower'
                    word='False approval' if a['wrong'] else 'Verified release' if a['verified'] else 'Review' if a['verdict']=='review' else 'Miss'
                    cards.append(f'<article><h2>#{i} · {title}</h2><strong>{word}</strong> · {a["seconds"]:.2f} s · Tray support {"yes" if a["supported"] else "no"} · Active bond {"yes" if a["bond"] else "no"}<section>{pictures}</section></article>')
                results.append(dict(case=r,first=first,initial=b.score(e),arms=actions))
            summary=b.summary(results)
            b.ex.dump(output/'evidence.json',dict(origin=origin,summary=summary,rows=results))
            style='body{max-width:1000px;margin:auto;padding:3%;font:17px/1.45 system-ui;background:#f5f4ef;color:#152632}article{background:white;border-radius:15px;padding:20px;margin:14px 0}section{display:flex;gap:6px;margin-top:15px}img{width:100%;border-radius:7px}h2{margin:0 0 5px}strong{color:#096750}small{overflow-wrap:anywhere}'
            header='<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Proof of Done · Rerun</title><style>'+style+'</style><h1>Proof of Done</h1><p>'+origin['source']+' · '+origin['engine']+' · Offline physics</p><small>'+origin.get('sha256','')+'</small><p>These are selected examples. A supported block may still be attached. The full observations and four policy results are in <a href="evidence.json">evidence.json</a>.</p>'
            (output/'report.html').write_text(header+''.join(cards))
            return summary
    finally:
        camera.sidecam=old
        hard_failures.LOW_Z=original_height
        recovery.CENTERS.update(centers)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--scene',type=Path,help='Trusted SO-101 Cyberwave export ZIP')
    p.add_argument('--case',type=int,choices=range(1,241),metavar='1..240')
    p.add_argument('--out',type=Path)
    p.add_argument('--no-open',action='store_true')
    args=p.parse_args()
    if args.scene or args.case:
        folder=(args.out or Path('report-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'))).resolve()
        raw=args.scene.resolve() if args.scene else None
        os.chdir(HERE)
        try:
            print(json.dumps(report(folder,raw,[args.case] if args.case else [5,182,222]),indent=2))
        except (ValueError,RuntimeError,zipfile.BadZipFile,OSError,ET.ParseError,KeyError) as err:
            p.error(str(err)+'. No reference model substituted.')
        target=folder/'report.html'
    else:target=HERE/'index.html'
    print(target)
    if not args.no_open:webbrowser.open(target.as_uri())
