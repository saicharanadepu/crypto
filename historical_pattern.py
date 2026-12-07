"""Experimental historical analog strategy; no future bars used at signal time."""
import numpy as np
import pandas as pd

def detect_pattern(d,side,model):
    out={"Direction":"Long" if side==1 else "Short","Stage":"WAIT","Model":model,"Strategy ID":"PAT01"}
    n=20; horizon=10
    if len(d)<240: return out
    c=d.close.to_numpy(dtype=float); h=d.high.to_numpy(dtype=float); l=d.low.to_numpy(dtype=float)
    if not np.isfinite(c).all() or np.any(c<=0): return out
    def shape(x):
        y=np.log(x/x[0]); scale=np.std(y)
        return y/scale if scale>1e-9 else None
    current=shape(c[-n:])
    if current is None: return out
    matches=[]
    for end in range(n-1,len(c)-n-horizon, horizon):
        old=shape(c[end-n+1:end+1])
        if old is None: continue
        dist=float(np.sqrt(np.mean((old-current)**2)))
        if dist<=0.65: matches.append((dist,end))
    chosen=[]
    for dist,end in sorted(matches):
        if all(abs(end-j)>=n+horizon for _,j in chosen): chosen.append((dist,end))
        if len(chosen)==12: break
    if len(chosen)<5: return out
    returns=[side*(c[j+horizon]/c[j]-1) for _,j in chosen]
    rate=sum(r>0 for r in returns)/len(returns)
    if rate<0.7 or np.median(returns)<=0: return out
    if not (c[-1]>max(h[-11:-1]) if side==1 else c[-1]<min(l[-11:-1])): return out
    atr=float(np.mean(np.maximum(h[-14:]-l[-14:],np.maximum(abs(h[-14:]-c[-15:-1]),abs(l[-14:]-c[-15:-1])))))
    entry=float(c[-1]); stop=float(min(l[-5:])-.2*atr if side==1 else max(h[-5:])+.2*atr)
    risk=side*(entry-stop)
    if not np.isfinite(risk) or risk<=0 or stop<=0 or entry+side*3*risk<=0: return out
    stamp=pd.to_datetime(d.timestamp.iloc[-1],unit="s",utc=True)
    out.update({"Stage":"RETEST","Reference entry":entry,"Stop":stop,"TP1":entry+side*risk,"TP2":entry+side*2*risk,"TP3":entry+side*3*risk,"Signal UTC":str(stamp),"Last event UTC":stamp,"Age (candles)":0,"Strategy version":"pattern-v1","Events":f"Historical analog breakout: {len(chosen)} matches, {rate:.0%} directional follow-through (not win rate)"})
    return out
