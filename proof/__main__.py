"""python3 -m proof [--export]"""
import sys
import json
from .audit import audit,evaluate,HERE

if __name__=='__main__':
    if '--export' in sys.argv:
        (HERE/'summary.json').write_text(json.dumps(evaluate(),sort_keys=True,indent=2)+'\n')
    audit()
