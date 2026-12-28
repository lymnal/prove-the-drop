"""Check both packaged HTML editions, source paths and content without a web service."""
import base64, json, re, subprocess
from pathlib import Path
from html.parser import HTMLParser
from report import evaluate

ROOT=Path(__file__).resolve().parent.parent


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids=[]
        self.hrefs=[]

    def handle_starttag(self, tag, attrs):
        attrs=dict(attrs)
        if 'id' in attrs:
            self.ids.append(attrs['id'])
        if 'href' in attrs:
            self.hrefs.append(attrs['href'])


def test(path,portable):
    page=path.read_text()
    parser=Links()
    parser.feed(page)
    assert len(parser.ids)==len(set(parser.ids))
    for ref in parser.hrefs:
        if ref.startswith('#'):
            assert ref[1:] in parser.ids, ref
        elif ref.startswith('http'):
            assert not portable, ref
        else:
            assert (ROOT/ref).exists(), ref
    if portable:
        assert 'https://' not in page
        raw=page.split('data:video/mp4;base64,')[1].split('"')[0]
        assert base64.b64decode(raw)==(ROOT/'demo/ProveTheDrop.mp4').read_bytes()
    js=page.split('<script>')[-1].split('</script>')[0]
    assert set(re.findall(r"\$\('([^']+)'\)",js)).issubset(set(parser.ids))
    subprocess.run(['node','--check'],input=js,text=True,check=True)
    data=lambda key:json.loads(page.split('id="'+key+'">')[1].split('</script>')[0])
    runs=data('records')
    assert [r['id'] for r in runs if r['after']=='done']==[1,4,6]
    assert [r['id'] for r in runs if r['after']=='review']==[2,3,5]
    pairs=json.loads(re.search(r'const pairs=(.*?);',js).group(1))
    assert sorted(i for pair in pairs for i in pair)==list(range(6))
    for pair in pairs:
        assert {runs[i]['after'] for i in pair}=={'done','review'}
    for r in runs:
        for frame,number in zip(r['frames'],[r['low'],r['high'],r['end']],strict=True):
            for view in ['desk','side']:
                path0=ROOT/'hosted'/'evidence_v2'/('run_'+str(r['id']))/f'look_{number}_{view}.jpg'
                assert base64.b64decode(frame[view].split(',')[1])==path0.read_bytes()
    assert data('followup')==evaluate()
    proof=data('externalCases')
    assert proof['result']==json.loads((ROOT/'proof/summary.json').read_text())
    for n in ('1','7','18'):
        for stage in ('low','high'):
            for view in ('side','desk'):
                raw=proof['frames'][n][stage][view]
                assert base64.b64decode(raw.split(',')[1])==(ROOT/f'proof/frames/{n}-{stage}-{view}.jpg').read_bytes()
    print(path.name, 'links, controls, JS syntax, 3 pairs, 48 JPEGs and local tables checked')


if __name__=='__main__':
    test(ROOT/'index.html',False)
    test(ROOT/'logs'/'ProveTheDrop.html',True)
