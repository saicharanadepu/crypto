"""V6 research-only evidence and risk gates; no execution."""
import math
def assess(workers):
    t=workers.get("technical",{})
    if t.get("status")!="ok": return {"state":"UNAVAILABLE","reason":"Technical data missing"}
    f=t["data"].get("frames",{})
    trends=[f.get(k,{}).get("trend") for k in ("Daily","4H","1H")]
    if any(v not in ("bullish","bearish","mixed") for v in trends): return {"state":"UNAVAILABLE","reason":"Incomplete swing context"}
    missing=[k for k in ("dominance","liquidity","derivatives","sentiment") if workers.get(k,{}).get("status")!="ok"]
    return {"state":"WATCH" if len(set(trends))==1 and trends[0]=="bullish" else "EXIT REVIEW" if len(set(trends))==1 and trends[0]=="bearish" else "WAIT","missing":missing,"entry_approved":False,"reason":"Unvalidated strategy; no entry approval","trends":trends}
def position_limit(equity,risk_fraction,entry,stop,exposure_fraction):
    vals=(equity,risk_fraction,entry,stop,exposure_fraction)
    if not all(math.isfinite(v) and v>0 for v in vals) or not stop<entry or risk_fraction>1 or exposure_fraction>1: raise ValueError("Invalid long risk inputs")
    return min(equity*exposure_fraction,equity*risk_fraction/(1-stop/entry))
def backtest(rows,fee=.002):
    """Fixed 20/50 daily baseline; next open execution, final liquidation."""
    if not 0<=fee<1: raise ValueError("Invalid fee")
    if len(rows)<52: raise ValueError("Insufficient history")
    for i,r in enumerate(rows):
        if not all(math.isfinite(float(r[k])) and float(r[k])>0 for k in ("open","close")): raise ValueError("Invalid price")
        if i and r["timestamp"]-rows[i-1]["timestamp"]!=86400: raise ValueError("Daily gap")
    cash=1.; units=0.; peak=1.; dd=0.; trades=0
    for i in range(50,len(rows)):
        c=[float(r["close"]) for r in rows[i-50:i]]
        bullish=c[-1]>sum(c[-20:])/20>sum(c)/50
        p=float(rows[i]["open"])
        if bullish and not units: units=cash*(1-fee)/p;cash=0;trades+=1
        elif not bullish and units: cash=units*p*(1-fee);units=0
        value=cash+units*float(rows[i]["close"]);peak=max(peak,value);dd=max(dd,1-value/peak)
    end=cash+units*float(rows[-1]["close"])*(1-fee)
    dd=max(dd,1-end/peak)
    return {"net_return":end-1,"max_drawdown":dd,"entries":trades,"benchmark":float(rows[-1]["close"])/float(rows[50]["open"])*(1-fee)**2-1}
