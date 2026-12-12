"""Original 120 bpm stereo score and spot effects. No samples or source-post audio."""
from pathlib import Path
import wave
import numpy as np
from scipy.signal import butter, sosfilt

SR=48000
def track(path:Path,duration:int,social=False):
    rng=np.random.default_rng(31)
    mix=np.zeros((int(duration*SR),2))
    def put(t,z,pan=0):
        a=round(t*SR)
        b=min(len(mix),a+len(z))
        if a<0 or b<=a:return
        mix[a:b]+=z[:b-a,None]*np.sqrt([1-pan,1+pan])
    def seconds(d):return np.arange(int(SR*d))/SR
    def phase(t,n):
        return 2*np.pi*440*2**((n-69)/12)*t
    def note(start,n,d,volume,decay,pan=0,bell=0,attack=120):
        t=seconds(d)
        p=phase(t,n)
        env=(1-np.exp(-t*attack))*np.exp(-decay*t)*(1-np.exp((t-d)*45))
        put(start,volume*env*(np.sin(p+bell*np.exp(-7*t)*np.sin(p*2.01))+.19*np.sin(2*p)+.064*np.sin(3*p)),pan)
    def air(start,d,v,f,reverse=False,pan=0):
        t=seconds(d)
        n=sosfilt(butter(2,[f,min(f*2.6,18000)],btype='bandpass',fs=SR,output='sos'),rng.normal(size=len(t)))
        z=n*np.exp(-6*t/d)*v*np.minimum(t*260,1)
        put(start,z[::-1] if reverse else z,pan)
    def move(s):
        t=seconds(.72)
        shape=np.sin(t*np.pi/.72)**4
        white=rng.normal(size=len(t))
        for idx,(hz,pan) in enumerate(((470,-.68),(980,.6),(2350,.12))):
            band=sosfilt(butter(2,[hz,hz*1.7],btype='bandpass',fs=SR,output='sos'),white)
            put(s-.44+idx*.064,shape*band*(.039 if s in {1,2,24,27} else .068),pan)
        note(s,28,.86,.25,4)
        note(s,67,.115,.075,38,.25,2,380)
    cues=([0.5,1.75,3,6,8,10.5,12.5,14,19.5,22.5,24.5,26,29.5,32.5,36.5,38.5,40.5,45.5,51.5,54.25] if not social
          else [1,2.5,5,8,10.5,12])
    for cue in cues:move(cue)
    # Slowly beating dyads under sparse plucks and a syncopated bass.
    for bar in range((duration+3)//4):
        s=bar*4
        root=[33,29,36,31][bar%4]
        for k,interval in enumerate([12,19,26,34 if bar%4==3 else 31]):
            for detune,pan in [(-.052,-.62),(.052,.62)]:
                note(s+.045*k,root+interval+detune,5.7,.039,.46,pan,.22,3.4)
        for k in [0,3,5,8,11,13,15]:
            at=s+k*.25
            if (not social and 12.5<=at<14) or at>duration-2.2:continue
            n=root+24+[0,7,10,14,19,12,14,7][k%8]
            if bar%3==1:n+=12
            pan=(-1)**(k+bar)*.48
            note(at,n,.74,.083,5.3,pan,1.32)
            note(at+.375,n,.92,.035,4,-pan,.7)
    for j in range(2*duration):
        s=j*.5
        if s>=duration-2 or (not social and (s<3 or 12.5<=s<14)):continue
        root=[33,29,36,31][(j//8)%4]
        force=1 if (social or 14<=s<36.5) else .74
        if j%4!=3 or force==1:
            t=seconds(.39)
            put(s,force*.65*np.sin(2*np.pi*(48*t+2.55*(1-np.exp(-43*t))))*np.exp(-11*t))
            air(s,.045,.078,3900)
        note(s+.085,root+(7 if j%8==7 else 0),.38,.23*force,4.5)
        if j%4 in (1,3):
            air(s,.31,.115,1900,pan=.18)
            air(s+.011,.19,.066,5200,pan=-.3)
        air(s+.25,.13,.07,7200,pan=(-1)**j*.53)
        if force==1 and j%4==3:air(s+.375,.07,.065,8700,pan=.48)
    # The disappearing pulse makes room for the title and decision.
    ending=12 if social else 54.25
    for k,n in enumerate([33,45,52,59,64]):
        note(ending+.025*k,n,4,.15/(1+.17*k),1.12,(k-2)*.2,.25)
    if not social:
        # A film transport click becomes the cut marker and the final sonic logo.
        for j in range(13):
            at=.075+1.42*(j/12)**.79
            air(at,.034,.133,2350,pan=-.7+1.4*j/12)
            note(at,82-j%3*5,.062,.052,67,-.55+j*.09,.8,1100)
        for start in [3,14,26,32.5,40.5]:
            z=seconds(.48)
            put(start,.29*np.sin(2*np.pi*(43*z+5.4*(1-np.exp(-26*z))))*np.exp(-9*z))
            air(start-.30,.30,.085,1120,True,-.4)
            air(start,.68,.042,2750,False,.45)
        for j in range(24):
            at=14+j/4.9
            note(at,[69,76,81,83,88,83][j%6],.185,.026+.018*(j%4==0),17,-.6+1.2*j/24,1.65,540)
        for at in [20.37,23.39,32.92,33.96,36.5,38.5,46.47,46.59,46.71]:
            air(at,.074,.19,2150,pan=.2)
            note(at,76,.128,.106,26,-.22,1.4,600)
        for start,end in [(1.38,1.72),(12.94,13.98),(24.3,24.58),(40.22,40.5),(45.08,45.5),(51.08,51.5),(53.85,54.28)]:
            a,b=round(SR*start),round(SR*end)
            mix[a:b]*=(1-.91*np.sin(np.linspace(0,np.pi,b-a))**.55)[:,None]
        for j,n in enumerate([69,76,83,88]):
            note(54.32+j*.126,n,2.8,.125-j*.014,2.1,-.36+j*.24,.68,64)
            note(54.57+j*.126,n,2.2,.045,2.2,.26-j*.18,.34,64)
    mix=np.tanh(mix*1.26)*.90
    mix[:1200]*=np.linspace(0,1,1200)[:,None]
    mix[-SR:]*=np.linspace(1,0,SR)[:,None]
    with wave.open(str(path),'wb') as output:
        output.setparams((2,2,SR,0,'NONE',''))
        output.writeframes((mix*32767).astype('<i2').tobytes())
