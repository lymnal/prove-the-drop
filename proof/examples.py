"""Capture the actual sensor images from three pilot cases, before and after lifting."""
from . import experiment as ex
from PIL import Image
from io import BytesIO
import json
import sys

class Capture(ex.SensorTrial):
    def packet(self,*args):
        packet=super().packet(*args)
        self.photos.append(packet)
        return packet

def capture(write=False):
    cases=json.loads((ex.HERE/'plan.json').read_text())['cases']
    rows=[json.loads(s) for s in (ex.HERE/'cases.jsonl').read_text().splitlines()]
    folder=ex.HERE/'frames'
    if write:
        folder.mkdir(exist_ok=True)
    for n in (1,7,18):
        c=cases[n-1]
        t=Capture(ex.bench2.Station(c['layout'],c['block']),c)
        t.photos=[]
        t.desks=[]
        evidence={}
        stats,reads=t.run('probe52',ex.probe(t.desks,evidence,52),cache=False)
        row=rows[n-1]['arms']['probe52']
        if evidence!=row['evidence'] or any(row[k]!=stats[k] for k in row if k!='evidence'):
            raise ValueError('Pilot result changed')
        if abs(reads[-1].t-reads[0].t-evidence['interval_s'])>1e-6:
            raise ValueError('Unexpected starting frame')
        for packet,stage in [(t.photos[0],'low'),(t.photos[-1],'high')]:
            for name in ('side','desk'):
                frame=getattr(packet,name)
                stream=BytesIO()
                Image.fromarray(frame.image).save(stream,format='JPEG',quality=94,subsampling=0)
                path=folder/f'{n}-{stage}-{name}.jpg'
                if write:
                    path.write_bytes(stream.getvalue())
                if path.read_bytes()!=stream.getvalue():
                    raise ValueError(f'Frame differs: {path}')
        print(n,c['target'],c['color'],row['verdict'],row['bond'],reads[-1].reason)

if __name__=='__main__':
    capture('--write' in sys.argv)
