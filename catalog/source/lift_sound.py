"""Original procedural music and synthetic motion cues."""
import numpy as np,wave
rate=44100
a=np.zeros(rate*60)
def note(start,n,duration,v,bend=0,soft=False):
    pos=round(start*rate)
    t=np.arange(min(len(a)-pos,round(duration*rate)))/rate
    f=440*2**((n-69)/12)
    p=2*np.pi*(f*t+bend*t*t/(2*duration))
    env=(1-np.exp(-t*(7 if soft else 120)))*np.exp(-(2.8 if soft else 4)*t/duration)*np.clip((duration-t)*8,0,1)
    a[pos:pos+len(t)]+=v*env*(np.sin(p)+.19*np.sin(p*2.003)+.07*np.sin(3*p))
for i in range(20):
    s=3*i
    root,third=[(38,15),(34,16),(41,16),(36,16)][i%4]
    for x in [root,root+7,root+third,root+26]:note(s,x,4.2,.135 if x==root else .048,soft=True)
    if 2<=i<18:
        for j,d in enumerate([24,31,26,31]):note(s+.75*j,root+d,1.4,.041)
for t,ns in [(0,[69,76]),(2,[69]),(7.8,[64,57]),(10,[67,74]),(17.6,[69,74,81]),(23,[57,52]),(27,[74,69]),(36,[62,57]),(42,[64,71]),(50,[69,74]),(55,[74,81,86])]:
    for j,n in enumerate(ns):note(t+.145*j,n,2.25,.088)
for t,b in [(5,130),(10,-90),(15,110),(19,140),(21,-80),(24,110),(32,120),(38,-75)]:
    note(t,51,1.85,.065,b,True)
a[-rate*3:]*=np.linspace(1,0,rate*3)
with wave.open('../lift_sound.wav','wb') as w:
    w.setparams((1,2,rate,len(a),'NONE','not compressed'))
    w.writeframes((a*26000).clip(-32765,32765).astype('<i2').tobytes())
