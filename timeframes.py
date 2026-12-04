import pandas as pd

def setup(f):
    c=f.iloc[-1]; prior=f.iloc[-21:-1]; p=float(c.close)
    low=f.low; high=f.high
    pl=low.eq(low.rolling(5,center=True).min()) & low.rolling(5,center=True).count().eq(5)
    ph=high.eq(high.rolling(5,center=True).max()) & high.rolling(5,center=True).count().eq(5)
    tr=pd.concat([high-low,(high-f.close.shift()).abs(),(low-f.close.shift()).abs()],axis=1).max(axis=1)
    atr=float(tr.tail(14).mean())
    supports=sorted(set(low[pl & low.le(p)]),reverse=True)
    targets=sorted(set(high[ph & high.gt(p)]))
    s=supports[0] if supports else None
    t=targets[0] if targets else None
    lo=max(0,s-atr*.25) if s is not None else None
    hi=s+atr*.25 if s is not None else None
    stop=lo-atr*.5 if lo is not None else None
    avg=prior.volume.mean(); rv=float(c.volume/avg) if avg>0 else None
    trend=p>prior.close.mean()
    sweep=c.low<prior.low.min() and p>prior.low.min()
    breakout=p>prior.high.max()
    retest=hi is not None and c.low<=hi and c.high>=lo and p>hi and p>c.open and p>f.close.iloc[-2]
    rr=(t-p)/(p-stop) if t is not None and stop is not None and 0<stop<p<t else None
    near=hi is not None and atr>0 and lo<=p<=hi+atr*.5
    volume=rv is not None and rv>=1.5
    confirmed=bool(trend and (sweep or breakout or retest) and volume and rr is not None and rr>=2)
    status='Technical buy candidate' if confirmed else 'Support breakdown' if p<prior.low.min() else 'Near accumulation zone' if near else 'Awaiting confirmation'
    return {'Setup':status,'Close':p,'Buy low':lo,'Buy high':hi,'Next support':s,'Next TP':t,'Invalidation':stop if stop is not None and stop>0 else None,'RR at close':rr,'RVOL':rv,'Trend bullish':bool(trend),'Evidence':', '.join(k for k,v in [('trend',trend),('sweep',sweep),('breakout',breakout),('retest',retest),('volume',volume)] if v) or 'None'}

def multi(d,h):
    daily=setup(d); four=setup(h)
    out={f'{tf} {k}':v for tf,r in [('1D',daily),('4H',four)] for k,v in r.items()}
    out['Alignment']='Both technical candidates' if daily['Setup']==four['Setup']=='Technical buy candidate' else '4H countertrend caution' if four['Setup']=='Technical buy candidate' and not daily['Trend bullish'] else 'Not jointly confirmed'
    return out
