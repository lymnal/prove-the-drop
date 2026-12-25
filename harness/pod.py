"""Proof of Done. Local evidence tools for humans and stdio MCP clients."""
import argparse, hashlib, json, math, os, re, stat, subprocess, sys, tempfile, zipfile
from functools import lru_cache
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET
from statistics import mean
from time import perf_counter

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT/'engine'
SCENE = ROOT/'inbox'/'scene.zip'
URDF = ROOT/'inbox'/'CybModSO101.urdf'
NAMES = ('shoulder_pan','shoulder_lift','elbow_flex','wrist_flex','wrist_roll','gripper')
ARMS = ('static','blind','stop_high','return')
DIGEST = '4a32aae38edfc8e7c5541b11d3e0567cd8e3db0bbbc5198bf8886a6ff362cc34'
SOURCE = 'Saved local MuJoCo catalog benchmark, scripted faults'
GROUPS = ('all','park','jaw','adhesion')
def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def finite(x,where):
    if isinstance(x,float) and not math.isfinite(x): raise ValueError(f'Nonfinite number at {where}')
    if isinstance(x,dict):
        for k,v in x.items(): finite(v,f'{where}.{k}')
    elif isinstance(x,list):
        for i,v in enumerate(x): finite(v,f'{where}[{i}]')

def check_row(row,expected_id):
    """Reject a record that is corrupt, mislabelled, out of order or in the wrong units. Never repair it."""
    if not isinstance(row,dict) or not {'case','first','arms','injected'}<=set(row): raise ValueError(f'Trial {expected_id}: incomplete record')
    ident=row['case'].get('id')
    if type(ident) is not int or ident!=expected_id: raise ValueError(f'Trial ID mismatch: expected {expected_id}, found {ident!r}')
    at=f'trial {ident}'
    finite(row,at)
    if set(row['arms'])!=set(ARMS): raise ValueError(f'{at}: unpaired case')
    def reading(o,name):
        if not isinstance(o,dict) or not {'time','z','top','angle','decision'}<=set(o): raise ValueError(f'{at} {name}: missing measurement')
        for k in ('time','z','angle'):
            if type(o[k]) not in (int,float): raise ValueError(f'{at} {name}: {k} is not a number')
        if not -.175<=o['angle']<=1.746: raise ValueError(f'{at} {name}: jaw angle outside joint range, expected radians')
        if not 0<=o['z']<=.5: raise ValueError(f'{at} {name}: tool height out of reach, expected metres')
        if o['top'] is not None and not 0<=o['top']<480: raise ValueError(f'{at} {name}: edge row outside the image')
        if o['decision']=='done' and o['top'] is None: raise ValueError(f'{at} {name}: approval without a side frame')
    reading(row['first'],'first')
    for name,a in row['arms'].items():
        obs=a['observations']
        for k,o in enumerate(obs): reading(o,f'{name} observation {k+1}')
        times=[row['first']['time'],*(o['time'] for o in obs)]
        if any(t1<=t0 for t0,t1 in zip(times,times[1:])): raise ValueError(f'{at} {name}: measurements out of order')
        if not 0<=a['seconds']<=5.0001 or times[-1]-times[0]>a['seconds']+1e-3: raise ValueError(f'{at} {name}: elapsed time does not match the observations')
        if name in ('stop_high','return') and a['verdict']=='done' and len(obs)!=2: raise ValueError(f'{at} {name}: approval needs a frame before and after the lift')
        good=a['physics']['success'] and not a['bond']
        if (a['verified']!=(a['verdict']=='done' and good) or
            a['wrong']!=(a['verdict']=='done' and not good) or
            a['supported']!=(a['physics']['min_floor_N']>.001)): raise ValueError(f'{at} {name}: inconsistent result')
    return row

def parse(raw,expected=None):
    if expected and hashlib.sha256(raw).hexdigest()!=expected: raise ValueError('Benchmark changed. Restore the original ledger.')
    try: rows=[json.loads(x) for x in raw.splitlines()]
    except ValueError as exc: raise ValueError(f'Ledger is not valid JSON lines: {exc}') from None
    if len(rows)!=240: raise ValueError(f'Incomplete ledger: {len(rows)} of 240 trials')
    return [check_row(r,i) for i,r in enumerate(rows,1)]

@lru_cache(maxsize=1)
def records():
    return parse((ENGINE/'catalog_run/ledger.jsonl').read_bytes(),DIGEST)

def fresh(result,ids):
    """Accept only the trials that were asked for, in order. A mismatch stops here, saved results are never substituted."""
    if not isinstance(result,list) or len(result)!=len(ids): raise ValueError(f'Fresh run returned {len(result) if isinstance(result,list) else "no"} trials, expected {len(ids)}. No fallback used.')
    saved=json.loads((ENGINE/'catalog_run/plan.json').read_text())['cases']
    for row,i in zip(result,ids):
        check_row(row,i)
        if row['case']!=saved[i-1]: raise ValueError(f'Fresh trial {i} used different settings from the plan. No fallback used.')
    return result

def compare(group='all'):
    if group not in GROUPS: raise ValueError('Choose all, park, jaw or adhesion')
    rows = [r for r in records() if group=='all' or r['case']['condition']==group]
    result={}
    for method in ARMS:
        items=[r['arms'][method] for r in rows]
        result[method]=dict(verified=sum(a['verified'] for a in items),
            false_approvals=sum(a['wrong'] for a in items),supported=sum(a['supported'] for a in items),
            reviews=sum(a['verdict']=='review' for a in items),mean_seconds=round(mean(a['seconds'] for a in items),4))
    def wins(a,b,field):
        return [r['case']['id'] for r in rows if r['arms'][a][field] and not r['arms'][b][field]]
    return dict(source=SOURCE,hosted=False,group=group,cases=len(rows),methods=result,
        blind_only_verified=wins('blind','return','verified'),return_only_verified=wins('return','blind','verified'),
        support_gained_vs_stopping_high=len(wins('return','stop_high','supported')),
        support_lost_vs_stopping_high=len(wins('stop_high','return','supported')),
        note='Support alone cannot prove release. Time is simulated after the initial reading.')

def trial(case):
    if type(case)!=int or not 1<=case<=240: raise ValueError('Trial must be an integer from 1 through 240')
    row=records()[case-1]
    return dict(source=SOURCE,hosted=False,**compact(row))

def compact(row):
    obs = row['arms']['return']['observations']
    metrics={}
    if len(obs)==2:
        lo,hi=obs
        metrics['lift_mm']=round(1000*(hi['z']-lo['z']),3)
        if lo['top'] is not None and hi['top'] is not None:metrics['block_rise_px']=lo['top']-hi['top']
    return dict(case=row['case']['id'],condition=row['case']['condition'],target=row['case']['target'],
        initial=row['first']['decision'],angle_rad=round(row['first']['angle'],4),probe=metrics,
        injected=row['injected'],outcomes={k:{key:v[key] for key in ('verdict','verified','wrong','supported','bond','seconds')}
                for k,v in row['arms'].items()})

def inspect_zip(path):
    """Static, bounded inspection. Do not execute plugins or expand input onto disk."""
    if path.is_symlink() or path.parent.is_symlink() or not path.is_file():
        raise ValueError('Place a trusted local export at inbox/scene.zip. No fallback selected.')
    if path.stat().st_size>512*1024**2:raise ValueError('Archive too large')
    with zipfile.ZipFile(path) as z:
        entries=z.infolist()
        if len(entries)>4096 or sum(x.file_size for x in entries)>512*1024**2: raise ValueError('Archive too large')
        seen=set()
        for entry in entries:
            name=entry.filename
            p=PurePosixPath(name)
            if (not p.parts or p.is_absolute() or '..' in p.parts or '\\' in name or ':' in name
                    or p.as_posix().casefold() in seen or stat.S_ISLNK(entry.external_attr>>16)
                    or entry.flag_bits&1):raise ValueError('Invalid archive member')
            seen.add(p.as_posix().casefold())
        if 'mujoco_scene.xml' not in z.namelist() or z.getinfo('mujoco_scene.xml').file_size>8*1024**2:
            raise ValueError('Expected mujoco_scene.xml at the ZIP root, at most 8 MiB')
        raw=z.read('mujoco_scene.xml')
    if b'\x00' in raw or re.search(br'<!\s*(DOCTYPE|ENTITY)',raw,re.I):raise ValueError('Unsupported XML declarations')
    root=ET.fromstring(raw.decode('utf-8-sig'))
    world=root.find('worldbody')
    if root.tag!='mujoco' or world is None:raise ValueError('Expected MuJoCo worldbody')
    risky={'extension','plugin','include','attach','replicate','keyframe','flexcomp','composite'}
    for node in root.iter():
        if node.tag in risky:raise ValueError('Expected a flat export without extensions or includes')
        for k in ('file','meshdir','assetdir','texturedir'):
            s=node.get(k,'')
            if ':' in s or '\\' in s or s.startswith('/') or '..' in PurePosixPath(s).parts:
                raise ValueError('Nonlocal asset references are unsupported')
    joints=[x.get('name','') for x in world.iter('joint')]
    prefixes={s[:-len('shoulder_pan')] for s in joints if re.fullmatch(r'[0-9a-f]{32}__shoulder_pan',s)}
    arms=[p for p in prefixes if all(p+n in joints for n in NAMES)]
    ctrl=list(root.find('actuator')) if root.find('actuator') is not None else []
    movable=len(list(world.iter('freejoint')))+sum(j.get('type')=='free' for j in world.iter('joint'))
    reasons=[]
    if len(arms)!=1 or len(joints)!=6: reasons.append('Needs one SO-101 with six UUID-prefixed named joints')
    if movable:reasons.append('Contains a freely moving body')
    if len(ctrl)!=6 or any(n.tag!='position' for n in ctrl):reasons.append('Needs six position actuators')
    if (len(world.findall('body'))!=1 or any(n.tag in ('geom','camera','site') for n in world)
            or any(x.get('name','').split('__')[-1]!='wrist_cam' for x in world.iter('camera'))):reasons.append('Full scene or extra geometry. Preserve it for separate calibration.')
    if root.findall('equality/*'):reasons.append('Existing constraints need review')
    return dict(source='User-supplied ZIP, static inspection only',hosted=False,sha256=digest(path),
        named_arms=len(arms),joints=len(joints),numbered_joints=sum(bool(re.fullmatch(r'(?:.*__)?[1-6]',n)) for n in joints),
        free_bodies=movable,position_actuators=sum(x.tag=='position' for x in ctrl),
        cameras=len(list(world.iter('camera'))),bodies=len(list(world.iter('body'))),
        arm_only_candidate=not reasons,limitations=reasons,
        note='Candidate status is structural only. The rerun also checks kinematics, joint limits and timing.')

def scene():return inspect_zip(SCENE)

def simulate(source,ids):
    """CLI only. Always start fresh, isolate build outputs, never fall back to another arm."""
    import shutil
    for i in ids:trial(i)
    if len(ids)!=len(set(ids)):raise ValueError('Duplicate trial')
    if digest(ENGINE/'catalog_run/plan.json')!='386cf887948be0adc2a12e1f759f1d38699db73cc374524615b7283d30acf867':raise ValueError('Plan changed')
    start=perf_counter()
    with tempfile.TemporaryDirectory() as scratch:
        work=Path(scratch)
        dest=work/'engine'
        shutil.copytree(ENGINE,dest,ignore=shutil.ignore_patterns('*.so','*.pyc','__pycache__'))
        if source=='export':
            info=scene()
            if not info['arm_only_candidate']:raise ValueError(' '.join(info['limitations']))
            shutil.copyfile(SCENE,work/'scene.zip')
            sha=info['sha256']
            if digest(work/'scene.zip')!=sha:raise ValueError('Archive changed during copy')
        elif source=='catalog':
            sha=json.loads((ENGINE/'catalog_sources.json').read_text())['urdf']
            if not URDF.is_file() or URDF.is_symlink() or digest(URDF)!=sha:
                raise ValueError('Place the exact pinned public URDF in inbox/CybModSO101.urdf')
            shutil.copyfile(URDF,dest/'model/CybModSO101.urdf')
        else:raise ValueError('Use catalog or export')
        env={k:v for k,v in os.environ.items() if k in ('PATH','HOME','LANG','TMPDIR','SYSTEMROOT','PYTHONPATH','VIRTUAL_ENV','SDKROOT')}
        proc=subprocess.run([sys.executable,'worker.py',source,sha,*map(str,ids)],cwd=dest,
            env=env,timeout=240,capture_output=True,text=True)
        if proc.returncode:raise ValueError('Simulation stopped, no fallback. '+proc.stderr.strip().split('\n')[-1][:260])
        try: result=json.loads(proc.stdout)
        except ValueError: raise ValueError('Fresh run returned unreadable output. No fallback used.') from None
        fresh(result,ids)
    trials=[compact(r) for r in result]
    differences={}
    for row in trials:
        baseline=trial(row['case'])
        changes={key:{'baseline':baseline[key],'fresh':value} for key,value in row.items() if value!=baseline[key]}
        if changes:differences[str(row['case'])]=changes
    return dict(source=source+' arm + local fixtures, fresh MuJoCo physics',hosted=False,sha256=sha,
        wall_seconds=round(perf_counter()-start,3),trials=trials,changes_vs_catalog=differences)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('compare').add_argument('group',choices=GROUPS,nargs='?',default='all')
    sub.add_parser('trial').add_argument('case',type=int)
    sub.add_parser('inspect')
    sim=sub.add_parser('rerun')
    sim.add_argument('source',choices=['export','catalog'])
    sim.add_argument('ids',type=int,nargs='*',default=[5,182,222])
    args=p.parse_args()
    try:
        if args.cmd=='compare':obj=compare(args.group)
        elif args.cmd=='trial':obj=trial(args.case)
        elif args.cmd=='inspect':obj=scene()
        else:obj=simulate(args.source,args.ids)
        print(json.dumps(obj,indent=2,allow_nan=False))
    except (ValueError,KeyError,OSError,zipfile.BadZipFile,ET.ParseError,subprocess.TimeoutExpired) as exc:p.error(str(exc))

if __name__=='__main__':main()
