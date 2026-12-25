"""Free, read-only look before a paid run: right project, controller attached, joint names, nothing running. Starts nothing."""
import json
import sys
import time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from link import Abort, Link, plain                    # noqa: E402


def main():
    import cyberwave
    target, cw = json.loads((HERE/'target.json').read_text()), None
    try:
        cw = cyberwave.Cyberwave(mode='simulation', environment_id=target['environment_id'])
        link = Link(cw, target, time); link.connect()
        data = link.arm._data; meta = data.get('metadata') if isinstance(data, dict) else getattr(data, 'metadata', None)
        print(f'Ready. Controller: {(meta or {}).get("controller_policy_name") or "attached, no name"}. Joints: {", ".join(link.wire.values())}. No simulation is running.')
    except Abort as exc:
        raise SystemExit(f'Not ready: {exc}')
    except Exception as exc:
        raise SystemExit(f'Not ready: {type(exc).__name__}: {plain(exc)}')
    finally:
        if cw is not None:
            cw.disconnect()


if __name__ == '__main__':
    main()
