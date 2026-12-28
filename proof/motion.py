"""Render three local probes at quarter speed from their actual MuJoCo physics steps."""
import json
from pathlib import Path
import subprocess
from . import experiment as ex

def render():
    cases=json.loads((ex.HERE/'plan.json').read_text())['cases']
    rows=[json.loads(s) for s in (ex.HERE/'cases.jsonl').read_text().splitlines()]
    folder=ex.ROOT/'logs'/'motion'
    folder.mkdir(parents=True,exist_ok=True)
    for n in (1,7,18):
        c=cases[n-1]
        s=ex.bench2.Station(c['layout'],c['block'])
        trial=ex.SensorTrial(s,c)
        trial.desks=[]
        trace=[]
        features={}
        stats,_=trial.run('probe52',ex.probe(trial.desks,features,52),trace=trace,cache=False)
        row=rows[n-1]['arms']['probe52']
        if features!=row['evidence'] or any(row[k]!=stats[k] for k in row if k!='evidence'):
            raise ValueError('Changed result')
        print(n, 'physics steps',len(trace)-1,'time',stats['seconds'],flush=True)
        data=s.scratch
        # Same viewpoint as the side camera. Draw a clean replay without sensor faults.
        cmd=['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','rgb24','-s','720x480',
             '-r','30','-i','-','-an','-pix_fmt','yuv420p','-c:v','libx264','-threads','2',
             '-preset','fast','-crf','15','-movflags','+faststart',str(folder/f'case{n}.mp4')]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as pipe:
            for frame in range(round(stats['seconds']*120)+1):
                i=min(round(frame/(120*s.model.opt.timestep)),len(trace)-1)
                data.qpos[:]=trace[i]
                ex.bench2.B.mj.mj_forward(s.model,data)
                pipe.stdin.write(s.cam.shot(data,'side').tobytes())
            pipe.stdin.close()
            if pipe.wait():
                raise RuntimeError('Movie encoder failed')
if __name__=='__main__':
    render()
