"""Local SO-101 simulation only. Reuse frozen scenarios for a paired regression."""
import json
from pathlib import Path
import experiment as ex
from release_check import Evidence, Encoder
from score_release import score

def trial(row, model, camera, folder, fault=None):
    env = ex.setup(model, row)
    stream = Evidence(calibrated=True)
    steps = []
    for seq in (1,2):
        release = ex.perform(env) if seq == 1 else ex.recover(env)
        req = stream.request(row['target'], release*1000)
        def frame(view):
            ex.mj.mj_forward(model, env.data)
            t = float(env.data.time)
            img = camera.render(env.data, view)
            sample = ex.CapturedVideoFrame(img,1800000000+t,t,seq)
            packet = stream.ingest(view,sample)
            if folder:
                packet[0].image.save(folder/f"{row['id']:03}_{seq}_{view}.png")
            return packet
        desk = frame('desk')
        sides = []
        if row['interrupt']:
            sides.append(None)
            env.settle(.030)
        sides.append(frame('side'))
        now = float(env.data.time)*1000
        angle = float(env.data.joint('gripper').qpos[0])
        jaw = Encoder(req.nonce if fault!='mismatch' else 'other',seq,
                      now if fault!='stale' else now-300,angle)
        result = stream.decide(req,desk,sides,None if fault=='missing' else jaw,now)
        # Independent scorer advances only a copy, after the verdict.
        steps.append(dict(angle_rad=angle, time_ms=now, result=result, truth=score(env)))
        if not result['retry']:
            break
    return dict(scenario=row,steps=steps)

def run(out):
    ex.validate()
    model=ex.mj.MjModel.from_xml_path(str(ex.SORT_SCENE))
    cam=ex.Cameras(model)
    out.mkdir()
    with (out/'trials.jsonl').open('x') as log:
        for row in ex.protocol():
            record=trial(row,model,cam,out if row['id'] in (5,17) else None)
            print(json.dumps(record,allow_nan=False),file=log,flush=True)

if __name__=='__main__':
    import sys
    run(Path(sys.argv[1]))
