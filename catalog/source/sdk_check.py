"""Offline structural checks against a local SDK wheel, no installation or connection."""
import ast,sys,zipfile,json
from pathlib import Path
from hashlib import sha256
def check(wheel):
    with zipfile.ZipFile(wheel) as z:
        frame=z.read('cyberwave/sensor/frame.py')
        if frame!=Path('sdk_frame.py').read_bytes():
            raise ValueError('Frame implementation changed. Review before use.')
        checked={}
        for module,name,params in [('resources','export_mujoco_scene',['environment_id','output_path']),
                                    ('scene','add_twin',['asset_key','name','position','fixed_base'])]:
            tree=ast.parse(z.read('cyberwave/'+module+'.py'))
            f=next(f for f in ast.walk(tree) if isinstance(f,ast.FunctionDef) and f.name==name)
            names=[x.arg for x in f.args.args+f.args.kwonlyargs]
            if not set(params)<=set(names):raise ValueError('Signature changed for '+name)
            checked[name]=names
    return dict(wheel=wheel.name,sha256=sha256(wheel.read_bytes()).hexdigest(),frame_source_matches=True,
                methods=checked,connected=False)
if __name__=='__main__':print(json.dumps(check(Path(sys.argv[1])),indent=2))
