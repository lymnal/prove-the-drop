"""Offline integrity and scoring audit. Python 3.10+, standard library only.

This checks the shipped files and measured heights. Run judge.sh to recompute
the camera decisions separately. Local hashes are not external timestamps.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from challenge.report import evaluate, require

ROOT=Path(__file__).resolve().parent
HOST=ROOT/'hosted'


def rows(path):
    return [json.loads(s) for s in path.read_text().splitlines()]


def audit():
    # Preserve the earlier public record. Only replaced or newly added paths
    # have an entry in the release supplement. Reject duplicate paths per list.
    entries={}
    for path in (ROOT/'SHA256SUMS',ROOT/'proof'/'RELEASE.sha256'):
        seen=set()
        for entry in path.read_text().splitlines():
            expected,name=entry.split('  ',1)
            file=(ROOT/name).resolve()
            require(file.is_relative_to(ROOT) and file not in seen, 'Unexpected or duplicate path')
            seen.add(file)
            entries[file]=(name,expected)
    for file,(name,expected) in entries.items():
        require(hashlib.sha256(file.read_bytes()).hexdigest()==expected,'Mismatch in '+name)
    require(len(entries)==742,'Missing checksum entries')
    print(f'{len(entries)} files match the release manifest.')
    plan=json.loads((HOST/'plan.json').read_text())
    counts={'review':0,'done':0}
    for spec in plan['episodes']:
        path=HOST/'evidence_v2'/('run_'+str(spec['id']))
        info=json.loads((path/'run.json').read_text())
        require(info['episode']==spec and info['status']=='finished' and info['simulation_stopped'] is True,
                'Incomplete or mismatched episode')
        require(info['plan']==hashlib.sha256((HOST/'plan.json').read_bytes()).hexdigest(), 'Hosted plan differs')
        frames=[l for l in rows(path/'looks.jsonl') if 'end' not in l['after']]
        positions=rows(path/'block.jsonl')
        def height(look):
            valid=[p for p in positions if 0 <= look['now']-p['rx'] <= 2]
            require(bool(valid),'No recent block report')
            return valid[-1]['message']['position']['z']*1000
        require(frames[1]['after']==['Open'] and frames[2]['after']==['Lift'], 'Unexpected lift order')
        rise=height(frames[-1])-height(frames[1])
        score='review' if rise>=40 else 'done' if abs(rise)<3 else 'unclear'
        require(score==spec['expect']==info['verdict'], 'Outcome differs from the recorded verdict')
        counts[score]+=1
        print(f"Run {spec['id']}   {abs(rise):4.1f} mm   {score}")
    require(counts=={'review':3,'done':3},'Missing a hosted outcome')
    require(evaluate()==json.loads((ROOT/'challenge/summary.json').read_text()), 'Follow-up differs')
    print('Six measured outcomes and 306 paired local results checked.')
    from proof.audit import audit as check_probes
    check_probes()
    print('Use ./judge.sh --no-open to recompute the decisions from the images.')


if __name__=='__main__':
    audit()
