import pandas as pd
def intelligence(d,h):
    c=d.close; last=d.iloc[-1]; prev=d.iloc[-21:-1]
    delta=c.diff(); gain=delta.clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean(); loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    rsi=100-100/(1+gain/loss.replace(0,float('nan')))
    rsi=rsi.mask((loss==0)&(gain>0),100).mask((loss==0)&(gain==0),50)
    pivots=[]
    for i in range(2,len(d)-2):
        w=d.iloc[i-2:i+3]
        if d.low.iloc[i]==w.low.min() and (w.low==w.low.min()).sum()==1: pivots.append(i)
    div=False
    if len(pivots)>=2:
        x,y=pivots[-2:];div=bool(d.low.iloc[y]<d.low.iloc[x] and rsi.iloc[y]>rsi.iloc[x] and len(d)-1-y<=10)
    avg=prev.volume.mean(); rv=float(last.volume/avg) if avg>0 else None
    sweep=bool(last.low<prev.low.min() and last.close>prev.low.min())
    breakout=bool(last.close>prev.high.max())
    breakdown=bool(last.close<prev.low.min())
    trend='Above 20-day average' if last.close>prev.close.mean() else 'Below 20-day average'
    gaps=[]
    for i in range(2,len(h)):
        lo=float(h.high.iloc[i-2]); hi=float(h.low.iloc[i])
        if hi>lo and (i==len(h)-1 or h.low.iloc[i+1:].min()>hi): gaps.append((lo,hi))
    gap=gaps[-1] if gaps else (None,None)
    duration=[]
    if 'time' in d:
        duration=[(d.time.iloc[y]-d.time.iloc[x])/86400000 for x,y in zip(pivots,pivots[1:])]
    return {'Daily trend':trend,'Daily RSI':round(float(rsi.iloc[-1]),2),'Daily RVOL':round(rv,2) if rv is not None else None,'Bullish RSI divergence':div,'Daily liquidity sweep':sweep,'Daily range breakout':breakout,'Daily range breakdown':breakdown,'Untouched bullish FVG low':gap[0],'Untouched bullish FVG high':gap[1],'Observed low cycles':len(duration),'Median low cycle days':float(pd.Series(duration).median()) if duration else None,'Days since confirmed low':len(d)-1-pivots[-1] if pivots else None}
