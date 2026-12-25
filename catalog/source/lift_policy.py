"""No simulator state or fault labels. Side coordinates use calibrated image rows."""
import math

def classify(before,after):
    if before['decision']!='done' or not 0 < after['time']-before['time'] <= 1.25:
        return 'review'
    dz=1000*(after['z']-before['z'])
    if not 10 <= dz <= 20: return 'review'
    a,b=before['top'],after['top']
    if a is None or b is None or not all(map(math.isfinite,(a,b))):return 'review'
    rise=a-b
    if rise>=8 and after['decision']=='miss' and after['reason']=='block above resting height':
        return 'retained'
    if abs(rise)<=4 and after['decision']=='done':
        return 'done'
    return 'review'
