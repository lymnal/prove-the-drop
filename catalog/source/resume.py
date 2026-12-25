"""Continue after the disclosed timeout assertion on the first long repick."""
from lift_bench import *
if __name__=='__main__':
    ex.validate()
    before=json.loads(Path('initial/freeze.json').read_text())
    for k,v in before['files'].items():
        p=(Path('initial')/k) if k in ('PROTOCOL.md','lift_bench.py') else Path(k)
        assert hashlib.sha256(p.read_bytes()).hexdigest()==v
    assert before['cases']==design()
    dest=Path('fresh')
    dest.mkdir()
    ex.dump(dest/'freeze.json',dict(files=hashes(),cases=design(),mujoco=mj.__version__))
    data=Path('trial_run/ledger.jsonl').read_text()
    n=len(data.splitlines())
    assert n>=400 and n<=424
    cases=design()
    # Replay full ordinary group, retain the first 400 unchanged.
    import camera
    camera.compile_renderer()
    with (dest/'ledger.jsonl').open('x') as fp,mp.get_context('spawn').Pool(4,initializer=initialize) as pool:
        fp.writelines(data.splitlines(True)[:400])
        for rec in pool.imap(trial,cases[400:]):
            print(json.dumps(rec,allow_nan=False),file=fp,flush=True)
    assert Path('fresh/ledger.jsonl').read_text().splitlines()[:n]==data.splitlines()
