import time
import numpy as np
import pandas as pd
import requests
from historical_pattern import swing_points
from altcoin_market_data import endpoints, INTERVALS, candles

def historical_range(symbol,step,start,end):
    a=int(pd.Timestamp(start,tz="UTC").timestamp()); b=int((pd.Timestamp(end,tz="UTC")+pd.Timedelta(days=1)).timestamp())
    market=candles(symbol,step).attrs.get('market')
    if not market: raise ValueError('Current market identity unavailable')
    return fetch_range(symbol,step,a,b,market)

def fetch_range(symbol,step,a,b,market):
    if b>time.time() or b<=a: raise ValueError("Choose a completed historical date range")
    if (b-a)//step>20000: raise ValueError("Range exceeds 20,000 candles; select a higher timeframe")
    for host,prefix,kind in endpoints():
        if kind!=market: continue
        try:
            rows=[]; cursor=a
            while cursor<b:
                r=requests.get(host+prefix+"/klines",params={"symbol":symbol,"interval":INTERVALS[step],"startTime":cursor*1000,"endTime":b*1000-1,"limit":1000},timeout=10)
                r.raise_for_status(); batch=r.json()
                if not batch: break
                rows.extend(x[:6] for x in batch)
                nxt=int(batch[-1][0])//1000+step
                if nxt<=cursor: raise ValueError("Pagination stalled")
                cursor=nxt
            d=pd.DataFrame(rows,columns=["timestamp","open","high","low","close","volume"]).astype(float)
            d.timestamp/=1000
            d=d[(d.timestamp>=a)&(d.timestamp+step<=b)].drop_duplicates("timestamp").sort_values("timestamp").reset_index(drop=True)
            if len(d)<20 or not d.timestamp.diff().dropna().eq(step).all() or d.timestamp.iloc[0]>=a+step or d.timestamp.iloc[-1]+2*step<=b: raise ValueError("Incomplete historical coverage")
            d.attrs.update(market=kind,host=host)
            return d,kind+' · '+host
        except (requests.RequestException,ValueError,TypeError,KeyError,IndexError): continue
    raise ValueError(f"{market} historical candles unavailable for {symbol}; check listing date and full range coverage")

def comparable_current(symbol,step,reference):
    end=int(time.time())//step*step
    count=min(20000,max(500,int(len(reference)*1.25)))
    start=max(end-count*step,int(reference.timestamp.iloc[-1])+step)
    required=len(swing_points(reference))
    current,_=fetch_range(symbol,step,start,end,reference.attrs['market'])
    while len(swing_points(current.iloc[:-1]))<required and len(current)<20000:
        previous=int(current.timestamp.iloc[0])
        earlier=max(end-20000*step,int(reference.timestamp.iloc[-1])+step,previous-max(500,len(current))*step)
        if earlier>=previous or previous-earlier<20*step: break
        try:
            extra,_=fetch_range(symbol,step,earlier,previous,reference.attrs['market'])
        except ValueError: break
        if int(extra.timestamp.iloc[-1])+step!=previous: break
        current=pd.concat([extra,current],ignore_index=True)
        current.attrs.update(reference.attrs)
    return current

def compare(reference,current,similarity=80):
    current=current[current.timestamp>reference.timestamp.iloc[-1]].reset_index(drop=True)
    if len(current)<20: raise ValueError('Insufficient non-overlapping current candles')
    p=swing_points(reference); q=swing_points(current.iloc[:-1])
    if len(p)<4: raise ValueError("Reference needs at least four confirmed swing pivots")
    if len(q)<len(p): raise ValueError(f"Waiting for comparable history: {len(q)} confirmed current swings / {len(p)} required; {len(current):,} candles available. Select an earlier or shorter reference range if needed.")
    q=q[-len(p):]
    def signature(points):
        prices=np.log([x[2] for x in points]); legs=np.diff(prices); durations=np.diff([x[0] for x in points])
        return np.r_[legs/max(np.linalg.norm(legs),1e-9),durations/max(sum(durations),1)]
    distance=float(np.linalg.norm(signature(p)-signature(q)))
    score=max(0.,100*(1-distance/2))
    side=-q[-1][1]; level=q[-2][2]; entry=float(current.close.iloc[-1]); stop=q[-1][2]
    risk=side*(entry-stop)
    confirmed=score>=similarity and p[-1][1]==q[-1][1] and side*(entry-level)>0 and side*(float(current.close.iloc[-2])-level)<=0 and risk>0 and entry+side*2*risk>0
    return dict(score=score,confirmed=confirmed,direction="Long" if side==1 else "Short",entry=entry if confirmed else None,stop=stop if confirmed else None,target=entry+side*2*risk if confirmed else None,reference=p,current=q)
