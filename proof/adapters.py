"""Read-only bridges from the station Reader, recorded packets or simulation SDK packets."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image
from .gate import Evidence, verify_release

ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'study'))
import policies as P

def thumb(a):
    return None if a is None else np.asarray(Image.fromarray(a).convert('L').resize((180,120)),np.int16)

def changed(a,b):
    if a is None or b is None or a.shape!=(120,180) or b.shape!=a.shape:
        return None
    return int((np.abs(a.astype(np.int16)-b.astype(np.int16))>25).sum())

def extract(low,high,center,desks=(None,None)):
    travel=P.moved_mm(low,high)
    return Evidence(bool(P.over_tray(low,center)),bool(high.valid),high.decision=='done',
                    float(travel) if travel is not None else None,float(high.t-low.t),
                    changed(low.alive,high.alive),changed(*desks))

def from_packets(reader, low, high, center, *, window_s):
    """Pass two existing E.Packets from a dedicated calibrated Reader session, in time order.

    For Cyberwave these can be the packets returned by runner.Run's look method.
    This function never opens an SDK connection or sends a command.
    """
    readings=[reader.read(p) for p in (low,high)]
    views=[thumb(p.desk.image) if p.desk is not None and r.valid else None
           for p,r in zip((low,high),readings)]
    e=extract(*readings,center,views)
    return e,verify_release(e,window_s=window_s)
