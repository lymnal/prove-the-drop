"""Local capture contract. The trusted producer must bind metadata at capture time.
Never sign a pre-existing image as a new observation. No network calls.
"""
from dataclasses import dataclass
from secrets import token_hex
import hashlib,hmac,json
from verifier import capture,verify

@dataclass(frozen=True)
class Request:
    target:str
    nonce:str
    release_ms:int

def begin(target,release_ms):
    return Request(target,token_hex(16),release_ms)

def tag(frame,req,key):
    if len(key)<32:raise ValueError('expected a private 32-byte session key')
    msg=json.dumps([1,req.target,req.nonce,req.release_ms,frame.attempt,frame.view,
                    frame.captured_ms,frame.digest],separators=(',',':'),allow_nan=False)
    return hmac.new(key,msg.encode(),hashlib.sha256).digest()

def seal(image,view,req,captured_ms,key):
    frame=capture(image,view,req.nonce,captured_ms)
    return frame,tag(frame,req,key)

class Session:
    """A single process, one verdict per request. Rotate keys per session."""
    def __init__(self,key):
        self._key=key
        self._used=set()
    def decide(self,req,desk,get_side,now):
        if req.nonce in self._used:
            return dict(decision='review',reason='request already evaluated',requested=0)
        self._used.add(req.nonce)
        def check(packet):
            if packet is None:return None
            try:
                f,sig=packet
                if hmac.compare_digest(sig,tag(f,req,self._key)):return f
            except (TypeError,ValueError,AttributeError):
                pass
            return None
        return verify(req.target,req.nonce,req.release_ms,now,check(desk),
                      lambda n:check(get_side(n)))
