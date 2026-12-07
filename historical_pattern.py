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


def swing_points(d, width=3):
    h=d.high.to_numpy(float); l=d.low.to_numpy(float)
    points=[]
    for i in range(width,len(d)-width):
        hi=h[i]>max(h[i-width:i]) and h[i]>max(h[i+1:i+width+1])
        lo=l[i]<min(l[i-width:i]) and l[i]<min(l[i+1:i+width+1])
        if hi==lo: continue
        p=(i,1 if hi else -1,float(h[i] if hi else l[i]))
        if points and points[-1][1]==p[1]:
            if p[1]*p[2]>p[1]*points[-1][2]: points[-1]=p
        else: points.append(p)
    return points

def detect_swing(d,side,model="Historical swing breakout"):
    out={"Direction":"Long" if side==1 else "Short","Stage":"WAIT","Model":model,"Strategy ID":"PAT02"}
    if len(d)<240: return out
    c=d.close.to_numpy(float); h=d.high.to_numpy(float); l=d.low.to_numpy(float)
    if not np.isfinite(c).all() or min(c)<=0: return out
    points=swing_points(d.iloc[:-1])
    if len(points)<6: return out
    cur=points[-6:]
    if cur[-1][1]!=-side: return out
    level=cur[-2][2]
    if not (side*(c[-1]-level)>0 and side*(c[-2]-level)<=0): return out
    def signature(p):
        prices=np.log([x[2] for x in p]); legs=np.diff(prices); durations=np.diff([x[0] for x in p])
        return np.r_[legs/max(np.linalg.norm(legs),1e-9),durations/max(sum(durations),1)]
    sig=signature(cur); matches=[]; last_end=-1
    # Reconstruct each historical setup using only pivots known before its breakout.
    for j in range(5,len(points)-6):
        p=points[j-5:j+1]
        if p[-1][1]!=-side or p[0][0]<=last_end: continue
        dist=float(np.linalg.norm(signature(p)-sig))
        if dist>.45: continue
        start=p[-1][0]+4; end=min(points[j+1][0]+3,cur[0][0]-11)
        for k in range(start,end):
            if side*(c[k]-p[-2][2])>0 and side*(c[k-1]-p[-2][2])<=0:
                matches.append(side*(c[k+10]/c[k]-1)); last_end=k+10; break
    if len(matches)<5 or np.mean(np.array(matches)>0)<.7 or np.median(matches)<=0: return out
    atr=float(np.mean(np.maximum(h[-14:]-l[-14:],np.maximum(abs(h[-14:]-c[-15:-1]),abs(l[-14:]-c[-15:-1])))))
    entry=float(c[-1]); stop=cur[-1][2]-side*.2*atr; risk=side*(entry-stop)
    if not np.isfinite(risk) or risk<=0 or min(stop,entry+side*3*risk)<=0: return out
    stamp=pd.to_datetime(d.timestamp.iloc[-1],unit="s",utc=True)
    out.update({"Stage":"RETEST","Reference entry":entry,"Stop":stop,"TP1":entry+side*risk,"TP2":entry+side*2*risk,"TP3":entry+side*3*risk,"Signal UTC":str(stamp),"Last event UTC":stamp,"Age (candles)":0,"Strategy version":"swing-v1","Events":f"Six-pivot swing breakout; {len(matches)} historical analogs; {np.mean(np.array(matches)>0):.0%} directional follow-through"})
    return out
