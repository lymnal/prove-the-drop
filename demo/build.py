"""Build ProveTheDrop.html, one offline file, from recorded data only.

    python build.py        needs clips.json (python clips.py 536) and ../holdout/analysis.json
"""
import base64, csv, hashlib, io, json, re, statistics, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; RUN = HERE.parent; ORIG = RUN/'catalog'
STRETCH = 488.    # mm of static stretch per tau^2 under the block's weight, measured in dev
NAMES = {'static': 'Trust the first check', 'blind': 'Blind retreat', 'blind_retry': 'Blind retreat + one repeat look', 'lift_return': 'Original 30 mm lift test', 'candidate': 'New 52 mm lift test'}


def hosted():
    """The six runs on Cyberwave, recomputed from the saved files, with the original side picture from the top of each lift."""
    from PIL import Image
    H = RUN/'hosted'; sys.path[:0] = [str(H), str(RUN/'study')]; import verify
    plan, out = json.loads((H/'plan.json').read_text()), []
    for i in range(1, 7):
        r = verify.one(H/'evidence_v2'/f'run_{i}', H/'calibration_hosted.json', plan); assert r['pass'], r['problems']
        b = io.BytesIO(); Image.open(H/'evidence_v2'/f'run_{i}'/'look_3_side.jpg').convert('RGB').crop((40, 46, 400, 266)).save(b, 'WEBP', quality=88)
        held = r['condition'] == 'held'; mm = f"{abs(r['block_mm']):.1f}"
        out.append(f'<figure class="shot"><img alt="Run {i}, top of the lift: the block {"came up with the jaw" if held else "stayed in the tray"}" src="data:image/webp;base64,{base64.b64encode(b.getvalue()).decode()}">'
                   f'<figcaption><b>Run {i}: {"asked a person" if held else "done"}</b><br>Block rose {mm} mm</figcaption></figure>')
    return ''.join(out)


def main():
    page = (ORIG/'ProofOfDone_Catalog.html').read_text()
    old = json.loads(re.search(r'type="application/json">(.*?)</script>', page, re.S)[1])
    rows = [json.loads(l) for l in (ORIG/'source/catalog_run/ledger.jsonl').read_text().splitlines()]
    new = json.loads((HERE/'clips.json').read_text())
    images, clips = dict(old['images']), {}
    for k, c in old['clips'].items():
        assert c['a'] == rows[c['trial']-1]['arms'][c['policy']] and c['first'] == rows[c['trial']-1]['first']
        assert len(new['readouts'][k]) == len(c['views']['side']) == len(c['views']['desk'])
        clips[k] = dict(c, readout=new['readouts'][k], settings=rows[c['trial']-1]['case'])
    for name, c in new['spot'].items():
        r = c['a']['readings']
        clips['spot_'+name] = dict(trial=c['trial'], policy=name, views=c['views'], readout=c['readout'], settings=new['spot_case'],
                                   first=dict(r[0], angle=r[0]['jaw']), a=dict(c['a'], observations=r[1:]))
    images.update(new['images']); used = {h for c in clips.values() for v in c['views'].values() for h in v}
    images = {h: images[h] for h in sorted(used)}
    table = lambda src, keys, names: [dict(key=k, name=names[k], **src[k]) for k in keys]
    olds = {k: dict(verified=sum(r['arms'][k]['verified'] for r in rows), false_approvals=sum(r['arms'][k]['wrong'] for r in rows),
                    supported=sum(r['arms'][k]['supported'] for r in rows), review=sum(r['arms'][k]['verdict'] == 'review' for r in rows),
                    mean_s=sum(r['arms'][k]['seconds'] for r in rows)/240) for k in ('static', 'blind', 'stop_high', 'return')}
    an = json.loads((RUN/'holdout/analysis.json').read_text()); P = an['primary']
    keep = ('verified', 'false_approvals', 'supported', 'review', 'mean_s')
    fresh = {k: {m: P[k][m] for m in keep} for k in NAMES}; c, b, l = fresh['candidate'], fresh['blind_retry'], fresh['lift_return']
    n = P['candidate']['n']; upper = 100*P['candidate']['false_per_approval_ci95'][1]; ties = an['paired_vs_blind_retry']['verified']
    text = (f"The rules were frozen before these {n:,} new starting states ran, across two tray and camera layouts. The new test verified {c['verified']}, up from {l['verified']}, and approved no attached block. The original approved {l['false_approvals']}."
            f"<br><br><strong>The strongest rival in this run was a blind retreat with a repeat look.</strong> It verified {b['verified']}, a statistical tie, and also made no false approval. The lift test left {c['supported']-b['supported']} more blocks supported and took {b['mean_s']-c['mean_s']:.2f} s less on average.")
    note = (f"Zero in {c['verified']} approvals still allows a true rate up to {upper:.2f}% (95% interval). Paired against the rival: {ties['only_first']} releases only the lift test verified, {ties['only_second']} only the rival, p = {ties['mcnemar_p']:.2f}. "
            "Faults were scripted and bond stretch stayed within 44 mm, so these are not real-world failure rates. The policy names here are plain-language labels for static, blind, blind_retry, lift_return and candidate in the CSV.")
    sweep = []; raw = json.loads((RUN/'dev/sweep.json').read_text())
    for tau in sorted({r['tau'] for r in raw} - {0}):
        for mm in (30, 52):
            v = [r['rise'] for r in raw if r['tau'] == tau and r['mm'] == mm]; assert len(v) == 12
            if None not in v: sweep.append(dict(lift_mm=mm, stretch_mm=round(STRETCH*tau*tau), rise_px=round(statistics.median(v))+0))
    st = json.loads((RUN/'stress/summary.json').read_text())['bands']['0.30-0.45']
    s2 = json.loads((RUN/'holdout2/analysis.json').read_text()); Q, soft = s2['primary'], s2['stretch']; assert s2['answers']['Q1_partial_retreat']['overall'] == 'rival wins'
    names2 = {'partial': 'Simpler test: lift 52 mm, one look', 'candidate': 'New 52 mm lift test', 'blind_retry': NAMES['blind_retry'], 'lift_return': NAMES['lift_return']}
    q, d = Q['partial'], Q['candidate']; pv = s2['paired']['partial']['verified']
    second = dict(title='Then a simpler test beat ours', rows=table({k: {m: Q[k][m] for m in keep} for k in names2}, names2, names2),
                  text=(f"We tried a rival we had missed: open the hand, back up 52 mm over the tray, look once, and lower the hand if the block came along. It takes no picture before the lift. We froze the rules again and ran {q['n']:,} new states with three layouts and three block sizes. "
                        f"<strong>The simpler test verified {q['verified']} releases and ours {d['verified']}.</strong> It left {q['supported']} blocks supported against {d['supported']}, and was {d['mean_s']-q['mean_s']:.2f} s faster. Neither approved an attached block."),
                  note=(f"Paired: {pv['only_second']} releases only the simpler test verified, {pv['only_first']} only ours, p < 0.001. Ours needs three good camera looks and the simpler one needs one, so bad images stop ours more often. Lifting over the tray still helps: both beat a blind retreat on blocks supported and time. "
                        f"With {soft['partial']['n']} softer bonds stretching 44 to 99 mm, the simpler test wrongly approved {soft['partial']['false_approvals']} and ours {soft['candidate']['false_approvals']}."))
    stress = f"After the main test we ran {st['candidate']['n']} more states with softer bonds, stretching 44 to 99 mm. The new lift wrongly approved {st['candidate']['false']}, the original {st['lift_return']['false']} and the blind retreat with a repeat look {st['blind_retry']['false']}. No method here is safe against a bond that soft."
    buf = io.StringIO(); w = csv.writer(buf, lineterminator='\n')
    w.writerow('id family layout target offset_mm bond_softness break_mm policy verdict verified false_approval supported active_bond seconds'.split())
    ledger = RUN/'holdout/ledger.jsonl'
    for r in map(json.loads, ledger.read_text().splitlines()):
        q = r['case']
        for k, a in r['arms'].items():
            if k == 'forced_probe': continue
            w.writerow([q['id'], q['family'], q['layout'], q['target'], ' '.join(map(str, q['offset'])), q['tau'], q['break_mm'], k, a['verdict'], *(int(a[f]) for f in ('verified', 'wrong', 'supported', 'bond')), a['seconds']])
    about = dict(name='Prove the Drop', software='Proof of Done', evidence='Local MuJoCo simulation with scripted faults. No hardware. The hosted Cyberwave runs are separate, in hosted/.',
                 arm='Cyberwave public SO-101 description, commit a7e2f178411f84b9b63f839afa9289500f1ef548',
                 original_ledger_sha256=hashlib.sha256((ORIG/'source/catalog_run/ledger.jsonl').read_bytes()).hexdigest(), new_ledger_sha256=hashlib.sha256(ledger.read_bytes()).hexdigest())
    data = dict(clips=clips, images=images, csvOld=old['csv'], csvNew=buf.getvalue(), sweep=sweep, stress=stress, second=second, about=about,
                old=table(olds, olds, {'static': 'Trust the first check', 'blind': 'Blind retreat', 'stop_high': 'Lift and stop', 'return': 'Original 30 mm lift test'}),
                fresh=dict(title=f'{n:,} new trials, rules frozen first', text=text, note=note, rows=table(fresh, NAMES, NAMES)))
    blob = json.dumps(data, separators=(',', ':')).replace('</', '<\\/')
    (HERE/'ProveTheDrop.html').write_text((HERE/'template.html').read_text().replace('__HOSTED__', hosted()).replace('__DATA__', blob))
    print(round(len(blob)/1e6, 2), 'MB'); print(text); print(note); print(sweep)


if __name__ == '__main__': main()
