"""Alternative for initial green releases. Sim only. One in-place open, longer lift, return on uncertainty."""
import math

def verify_separation(before,after):
    if before['decision']!='done' or after['decision']!='done':return False
    if not 0 < after['time']-before['time'] <= 1.25:return False
    if not 25<=1000*(after['z']-before['z'])<=35:return False
    a,b=before['top'],after['top']
    return a is not None and b is not None and all(map(math.isfinite,(a,b))) and abs(a-b)<=4

def separate(e,open_once,observe):
    p=e._tool_point().copy()
    open_once()
    low=observe(2)
    if low['decision']!='done':return 'review'
    goal=p.copy()
    goal[2]+=.030
    e._go(goal,e.prev[-1],.65)
    e.settle(.55)
    high=observe(3)
    if verify_separation(low,high):return 'done'
    e._go(p,e.prev[-1],.65)
    e.settle(.55)
    return 'review'
