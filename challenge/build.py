"""Package the standalone judge page from reviewed evidence and checked results."""
from pathlib import Path
import json
import base64
import sys
from report import evaluate

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
url='https://github.com/lymnal/prove-the-drop'


def local_cases():
    sys.path.insert(0,str(ROOT))
    from proof.audit import evaluate as audited
    result=audited()
    if result!=json.loads((ROOT/'proof/summary.json').read_text()):
        raise ValueError('Local evidence differs')
    frames={}
    for r in result['examples']:
        n=r['id']
        frames[n]={}
        for stage in ('low','high'):
            frames[n][stage]={}
            for view in ('desk','side'):
                path=ROOT/'proof/frames'/f'{n}-{stage}-{view}.jpg'
                frames[n][stage][view]='data:image/jpeg;base64,'+base64.b64encode(path.read_bytes()).decode()
    return dict(result=result,frames=frames)


def build():
    src = (HERE/'layout.html').read_text()
    data=evaluate()
    if data != json.loads((HERE/'summary.json').read_text()):
        raise ValueError('Follow-up summary has changed')
    source=ROOT/'logs/frames.json'
    if '--from-cache' not in sys.argv:
        from recordings import load
        frames=load()
    else:
        frames=json.loads(source.read_text())
    return (src.replace('__REPO__',url).replace('__LOCAL__','demo/ProveTheDrop.html')
            .replace('__JAW__',(HERE/'experiment.html').read_text())
            .replace('__EXPERIMENT__',(HERE/'experiment.js').read_text())
            .replace('__EVIDENCE__',json.dumps(local_cases(),separators=(',',':')))
            .replace('__INSPECT__',(HERE/'inspect.js').read_text())
            .replace('__RECORDS__',json.dumps(frames,separators=(',',':')))
            .replace('__SUMMARY__',json.dumps(data,separators=(',',':'))))


if __name__=='__main__':
    out=ROOT/'index.html'
    text=build()
    if '--portable' in sys.argv:
        out=ROOT/'logs'/'ProveTheDrop.html'
        film=base64.b64encode((ROOT/'demo/ProveTheDrop.mp4').read_bytes()).decode()
        text=text.replace('src="demo/ProveTheDrop.mp4"', 'src="data:video/mp4;base64,'+film+'"')
        text=text.replace('<a href="demo/ProveTheDrop.html">Compare a blind retreat ↗</a>', '<a href="#compare">Compare retreat ↓</a>')
        out.parent.mkdir(exist_ok=True)
        text=text.replace('Download the <a href="'+url+'">source and recordings</a>.', 'In the project archive, open the repository root.')
        text=text.replace('<a href="'+url+'">GitHub ↗</a>', '<a href="#film" id="watchTop">Film ↓</a>')
        text=text.replace("$('watch').onclick=()", "$('watchTop').onclick=$('watch').onclick=()")
        text=text.replace('Select a run to inspect its files.', 'Original source files are available in the project archive.')
        text=text.replace('''<a href="'''+url+'''/tree/main/hosted/evidence_v2/run_'+r.id+'">Run '+r.id+' ↗</a>''', "Run '+r.id+'")
        i=text.find('<div class="jump"><a href="'+url+'/blob/main/docs/EVIDENCE.md">')
        if i>=0:
            text=text[:i]+'<div class="jump"><a href="#viewer">Try another pair ↑</a>'+text[text.index('</div>',i):]
    if '--check' in sys.argv:
        if out.read_text()!=text:
            raise SystemExit('index.html differs from the evidence')
        print('Page and embedded evidence match the source files.')
    else:
        out.write_text(text)
        print(out.name,len(text.encode()),'bytes')
