"""Research-only event study using explicitly matched hourly USDT candles."""
import pandas as pd
import numpy as np

def event_study(event, coin, btc, as_of):
    t=pd.Timestamp(event["Unlock UTC"])
    now=pd.Timestamp(as_of)
    if t.tzinfo is None or now.tzinfo is None:
        raise ValueError("Timezone required")
    t=t.tz_convert("UTC")
    now=now.tz_convert("UTC")
    def prepare(frame):
        d=frame.copy()
        d.index=pd.to_datetime(d["timestamp"],unit="s",utc=True)+pd.Timedelta(hours=1)
        if d.index.has_duplicates: raise ValueError("Duplicate candles")
        d=d.sort_index()
        d=d[d.index<=now]
        for k in ("close","volume"):
            d[k]=pd.to_numeric(d[k],errors="coerce")
        return d
    c,b=prepare(coin),prepare(btc)
    # Reference is the last fully closed hour at or before the event.
    anchor=t.floor("h")
    result={"Pair":event["Pair"],"Unlock UTC":t.isoformat(),"Event status":event.get("Status","Unknown"),"Setup":"WAIT — research only"}
    for hours in (-168,-72,-48,-24,24,48,72,168):
        end=anchor+pd.Timedelta(hours=hours)
        label=f"{hours:+}h"
        if t+pd.Timedelta(hours=max(hours,0))>now:
            result[label+" status"]="Pending";continue
        idx=pd.date_range(min(anchor,end),max(anchor,end),freq="h")
        x,y=c.reindex(idx),b.reindex(idx)
        if not np.isfinite(x.close).all() or not np.isfinite(y.close).all() or (x.close<=0).any() or (y.close<=0).any():
            result[label+" status"]="Missing candles";continue
        cr=x.close.iloc[-1]/x.close.iloc[0]-1
        br=y.close.iloc[-1]/y.close.iloc[0]-1
        result[label+" return %"]=float(cr*100)
        result[label+" BTC adjusted pp"]=float((cr-br)*100)
        result[label+" drawdown %"]=float((1-x.close/x.close.cummax()).max()*100)
        result[label+" volatility %"]=float(x.close.pct_change().dropna().std()*100)
        result[label+" volume"]=float(x.volume.iloc[1:].sum()) if np.isfinite(x.volume.iloc[1:]).all() and (x.volume.iloc[1:]>=0).all() else None
        result[label+" status"]="Measured"
    return result

def calendar_rows(events, as_of, horizon=30):
    now=pd.Timestamp(as_of)
    rows=[]
    for e in events:
        t=pd.to_datetime(e.get("Unlock UTC"),utc=True,errors="coerce")
        if pd.isna(t): continue
        days=(t-now).total_seconds()/86400
        if -7<=days<=horizon:
            rows.append({**e,"Days to event":days,"Phase":"Past scheduled date" if days<0 else "Upcoming","Setup":"WAIT — research only"})
    return sorted(rows,key=lambda x:x["Days to event"])
