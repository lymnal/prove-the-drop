"""Re-render matched traces for the judge. Encode stills at 20 samples per simulated second."""
from transfer import *
from PIL import Image
from pick_place import JOINTS
from playground import check_pose
import io,base64
def frames():
    ex.validate()
    p=Path('../shots');p.mkdir(exist_ok=True)
    motions=Path('motions');motions.mkdir(exist_ok=True)
    rows=list(map(json.loads,open('station_b/ledger.jsonl')))
    m=assemble()
    cam=ex.Cameras(m)
    d=mj.MjData(m)
    for i,policy in [(5,'return'),(182,'return'),(182,'blind'),(222,'return'),(222,'blind')]:
        row=rows[i-1]
        e,first=state(m,cam,row['case'])
        trace=[]
        a=play(e,cam,row['case'],first,policy,trace)
        assert first==row['first'] and a==row['arms'][policy]
        name=f'{i}_{policy}'
        print(name,len(trace),flush=True)
        assert abs(a['seconds']-(len(trace)-1)*.005)<1e-5
        samples=[]
        last={}
        for k,q in enumerate(trace[::10]):
            d.qpos[:]=q
            mj.mj_forward(m,d)
            pose={j:float(d.joint(j).qpos[0]) for j in (*JOINTS,'gripper')}
            check_pose(pose)
            samples.append([round(k*.05,3),*pose.values()])
            for v in ['side','desk']:
                path=p/f'{name}_{v}_{k}.webp'
                frame=cam.render(d,v,scale=3 if v=='side' else 1)
                if v=='side':frame=frame[3*127:3*271,3*105:3*345]
                if k==0:Image.fromarray(frame).save(p/f'{name}_{v}.png')
                Image.fromarray(frame).save(path,'WEBP',quality=90,method=2)
        ex.dump(motions/f'{name}.json',dict(unit='radian',columns=['t_s',*JOINTS,'gripper'],trajectory=samples))
    ex.dump(motions/'manifest.json',{x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in sorted(motions.glob('*_*.json'))})
if __name__=='__main__':frames()
