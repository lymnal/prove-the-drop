"""Original synth bed and transition accents for the 90-second cut."""
import wave
import numpy as np
rate=44100
a=np.zeros(rate*90)
def tone(start,hz,duration,vol):
    begin=round(start*rate)
    n=min(round(duration*rate),len(a)-begin)
    if n<=0:return
    x=np.arange(n)/rate
    e=(1-np.exp(-x*65))*np.exp(-x*4/duration)*np.minimum(1,(duration-x)*10)
    a[begin:begin+n]+=vol*e*(np.sin(2*np.pi*hz*x)+.14*np.sin(4.004*np.pi*hz*x))
for i in range(30):
    t=i*3
    root=[146.832,110,130.813,97.999][i%4]
    tone(t,root,4.5,.145)
    tone(t+.75,root*3,2.8,.055)
    tone(t+1.5,root*2,2.4,.05)
    if i in range(6,21):
        tone(t+2.25,root*4,1.6,.033)
for i,t in enumerate([0,5,12,18,24,33,42,51,60,68,76,83]):
    for j,k in enumerate(([62,69,74] if i%2 else [69,65,62])):
        tone(t+.14*j,440*2**((k-69)/12),2,.09)
a[-rate*3:]*=np.linspace(1,0,rate*3)
with wave.open('../theme.wav','wb') as w:
    w.setparams((1,2,rate,len(a),'NONE','not compressed'))
    w.writeframes((a*30000).astype('<i2').tobytes())
