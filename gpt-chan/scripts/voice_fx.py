"""Time-domain stretch and split-band dialogue processing. Work per phrase at 24 kHz."""
import numpy as np
from scipy import signal as sig
from scipy.ndimage import gaussian_filter1d, gaussian_filter, maximum_filter1d

sr = 24000

def roll(x,hz,order=2):
    return sig.sosfilt(sig.butter(order,hz,btype='highpass',fs=sr,output='sos'),x)
def stretch(x,rate):
    if not .80 <= rate <= 1:
        raise ValueError("Only gentle lengthening (.80 to 1.00) is supported")
    if rate == 1:
        return x.copy()
    # Correlate actual waveforms. Prefer unmodified consonants over duplicate noise grains.
    n=round(len(x)/rate)
    source=np.pad(x,(0,3000))
    guide=roll(source,355,1)+.45*source
    hop=516
    prev=0
    out=np.zeros(n+2400)
    out[:hop]=x[:hop]
    for i in range(hop,n,hop):
        target=round(i*rate)
        width=444
        s=prev+hop
        start=max(target-195,prev+148)
        end=min(target+195,s)
        a=guide[s:s+width]
        b=guide[start:end+width]
        aa=a@a
        bb=np.cumsum(np.r_[0,b*b])
        bb=bb[width:]-bb[:-width]
        mix=2*np.correlate(b,a,'valid')/(aa+bb+1e-8)
        lags=target-np.arange(start,end+1)
        score=mix-.24*(lags/155)**2
        j=start+np.argmax(score)
        co=mix[j-start]
        if co<.44 and s-target<205:j=s
        elif co<.44:
            # Crossfade in the weakest local part to protect the leading edge of each syllable.
            j=target
        co=float(np.clip(2*(guide[j:j+width]@a)/(aa+np.sum(guide[j:j+width]**2)+1e-8),0,1))
        g=.5-.5*np.cos(np.pi*(np.arange(width)+.5)/width)
        fade=((1-g)*source[s:s+width]+g*source[j:j+width])/np.sqrt(1-2*(1-co)*g*(1-g))
        out[i:i+width]=fade
        out[i+width:i+hop]=source[j+width:j+hop]
        prev=j
    return out[:n]

def db(x):return 10*np.log10(x+1e-15)

def balance(y,ceiling=.772):
    # Ride broad vowel peaks, without clipping individual cycles.
    from scipy.ndimage import maximum_filter1d
    peak=maximum_filter1d(abs(y), 1050)
    b=1/np.maximum(peak/ceiling,1)
    return y*gaussian_filter1d(b,145)

def smooth(t, a, b):
    v=np.clip((t-a)/(b-a),0,1)
    return v*v*(3-2*v)
def interval(t, a,b,c,d):
    return smooth(t,a,b)*(1-smooth(t,c,d))

def treat(x,amount=1,spots=()):
    # Split-band de-essing, with a wide overlapping gain surface (no spectral gating).
    f,t,Z=sig.stft(x,sr,nperseg=624,noverlap=528,nfft=1024)
    F=f[:,None];T=t[None,:]
    A=abs(Z)**2*(4/3)*624/1024
    def level(lo,hi):
        return db(gaussian_filter1d(A[(f>=lo)&(f<hi)].sum(axis=0),1.35))
    voice=level(130,1500)
    a=level(1850,3350);b=level(3350,5250);c=level(5250,8700);d=level(8700,11990)
    def bell(center,bw):
        return np.exp(-.5*((F-center)/bw)**2)
    def cut(x,threshold,maxcut,k=.55):
        return np.clip((x-threshold)*k,0,maxcut)
    # Keep the body of vowels. Suppress the rough upper band only during bright attacks.
    loss=(.85*bell(243,103) - .6*bell(805,591) + 1.15*bell(3930,1510) +
          1.0*smooth(F,4900,8500) + 3.5*smooth(F,7900,10300)+ 12*smooth(F,9550,11750))
    loss=loss+(bell(2360,680)*cut(a,-29.3,3.5,.4) +
               bell(4200,880)*cut(b,-31,5.25,.44) +
               bell(6520,1340)*cut(c,-31.5,4.4,.44) +
               bell(9060,1180)*cut(d,-34.5,4.1,.40))
    for start,attack,release,end,center,width,cut_db in spots:
        if not (0 <= start < attack <= release < end <= len(x)/sr and 0 < center < sr/2 and width > 0 and 0 <= cut_db <= 12):
            raise ValueError("Invalid spot timing or frequency")
        loss+=interval(T,start,attack,release,end)*bell(center,width)*cut_db
    # High-frequency grain under sustained voiced sounds. Leave unvoiced consonants intact.
    noise=(1-smooth(np.maximum(b,c),-43,-29))*smooth(voice,-49,-31)
    loss+=noise*smooth(F,3300,6800)*4.75
    loss+=noise*bell(4110,1200)*.63
    loss=gaussian_filter(loss,(1.6,1.2))
    _,y=sig.istft(Z*10**(-loss*amount/20),sr,nperseg=624,noverlap=528,nfft=1024)
    return y[:len(x)]

def process(x, amount=1.02, gain_db=.78, spots=(), rides=()):
    if x.ndim != 1 or len(x) < 1100 or not np.isfinite(x).all() or not 0 <= amount <= 2:
        raise ValueError("Check mono waveform, duration and strength")
    y = treat(x, amount, spots) if amount else x.copy()
    t = np.arange(len(y))/sr
    g = np.zeros(len(y))
    for a,b,c,d,db_gain in rides:
        if not (0 <= a < b <= c < d <= len(y)/sr and abs(db_gain) <= 12):
            raise ValueError("Invalid gain ride")
        g += interval(t,a,b,c,d)*db_gain
    return balance(y * 10**((gain_db + g)/20), .751)
