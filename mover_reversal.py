"""Closed-candle futures mover research; no order execution."""
import time
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import requests
import streamlit as st

BASE="https://fapi.binance.com"
def api(path, **params):
    r=requests.get(BASE+path,params=params,timeout=12)
    r.raise_for_status()
    return r.json()

def candles(pair, interval, limit):
    raw=api("/fapi/v1/klines",symbol=pair,interval=interval,limit=limit)
    d=pd.DataFrame([x[:7] for x in raw],columns=["time","open","high","low","close","volume","end"]).astype(float)
    return d[d.end<time.time()*1000].reset_index(drop=True)

def setup(h):
    if len(h)<30: return {}
    a=h.iloc[-1]; prior=h.iloc[-21:-1]
    peak=prior.high.max(); draw=100*(1-a.close/peak)
    sweep=bool(a.high>peak and a.close<peak)
    # Sequential breaks of prior rolling support, then a later rejection.
    lows=h.low.shift(1).rolling(8).min()
    breaks=(h.close<lows)&(h.close.shift(1)>=lows.shift(1))
    ids=[i for i in range(max(20,len(h)-24),len(h)-1) if breaks.iloc[i]]
    choch=bool(ids); bos=len(ids)>=2
    gap=h.high<h.low.shift(2)
    retest=False; ob=False
    if bos:
        j=ids[-1]
        for k in range(max(2,j-2),min(j+3,len(h)-1)):
            if gap.iloc[k] and a.high>=h.high.iloc[k] and a.close<h.high.iloc[k] and h.close.iloc[k+1:-1].le(h.low.iloc[k-2]).all():
                retest=True
        bullish=h.iloc[max(0,j-6):j]
        bullish=bullish[bullish.close>bullish.open]
        if not bullish.empty:
            b=bullish.iloc[-1]
            ob=bool(a.high>=b.open and a.close<b.open and a.high<=b.high)
    exhaustion=bool(a.close<a.open and a.volume<prior.volume.mean())
    distribution=bool(draw>3 and a.close<prior.close.mean())
    score=10+10*sweep+10*exhaustion+10*distribution+20*choch+20*bos+10*retest+10*ob
    stop=max(a.high,h.high.iloc[-5:].max())*1.005
    entry=a.close; risk=stop-entry
    valid=bos and retest and ob and a.close<a.open and draw<45 and 0<risk<entry/3
    status="MOVE COMPLETED" if draw>=45 else "SHORT CANDIDATE" if valid else "WATCH SHORT" if choch else "DISTRIBUTION" if distribution else "PUMP ACTIVE"
    return {"Score":score,"Status":status,"Drawdown %":round(draw,2),"SFP":sweep,"CHoCH proxy":choch,"BOS proxy":bos,"FVG retest":retest,"OB retest":ob,"Exhaustion":exhaustion,"Entry":entry if valid else None,"SL":stop if valid else None,"TP1":entry-risk if valid else None,"TP2":entry-2*risk if valid else None,"TP3":entry-3*risk if valid else None,"Signal candle":int(a.time)}

@st.cache_data(ttl=300,show_spinner=False)
def scan(pairs):
    info=api("/fapi/v1/exchangeInfo")
    listed={x["symbol"] for x in info["symbols"] if x["status"]=="TRADING" and x["contractType"]=="PERPETUAL" and x["quoteAsset"]=="USDT"}
    def daily(p):
        if p not in listed: return p,None,"No verified Binance perpetual"
        try: return p,candles(p,"1d",12),None
        except Exception as e: return p,None,str(e)
    with ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(daily,pairs))
    history=[]; errors=[]; rows=[]
    for p,d,e in results:
        if e: errors.append({"Pair":p,"Reason":e}); continue
        if len(d)<2: errors.append({"Pair":p,"Reason":"Insufficient history"}); continue
        for i in range(max(1,len(d)-10),len(d)):
            history.append({"Pair":p,"Date":pd.to_datetime(d.time.iloc[i],unit="ms",utc=True).date().isoformat(),"Gain %":100*(d.close.iloc[i]/d.close.iloc[i-1]-1)})
    hist=pd.DataFrame(history)
    if hist.empty: return pd.DataFrame(),hist,pd.DataFrame(errors)
    hist["Rank"]=hist.groupby("Date")["Gain %"].rank(method="min",ascending=False)
    movers=hist[(hist["Gain %"]>=20)|((hist.Rank<=20)&(hist["Gain %"]>0))]
    def detail(item):
        p,g=item
        row={"Pair":p,"First mover":g.Date.min(),"Appearances":len(g),"Max daily gain %":round(g["Gain %"].max(),2)}
        try:
            h=candles(p,"1h",260)
            row.update(setup(h))
            if len(h)<30: raise ValueError("Insufficient hourly history")
            row["10d peak"]=h.high.tail(240).max()
            row["10d drawdown %"]=round(100*(1-h.close.iloc[-1]/row["10d peak"]),2)
            if row["10d drawdown %"]>=45:
                row.update({"Status":"MOVE COMPLETED",**{k:None for k in ["Entry","SL","TP1","TP2","TP3"]}})
            funding=api("/fapi/v1/premiumIndex",symbol=p)
            row["Funding %"]=float(funding["lastFundingRate"])*100
            oi=api("/futures/data/openInterestHist",symbol=p,period="1h",limit=2)
            row["OI change %"]=100*(float(oi[-1]["sumOpenInterest"])/float(oi[-2]["sumOpenInterest"])-1)
            if row["Status"]=="SHORT CANDIDATE" and (row["Funding %"]<-.05 or row["OI change %"]>10):
                row.update({"Status":"WATCH SHORT",**{k:None for k in ["Entry","SL","TP1","TP2","TP3"]}})
        except Exception as e:
            row.update({"Status":"DATA INCOMPLETE","Reason":str(e),**{k:None for k in ["Entry","SL","TP1","TP2","TP3"]}})
        return row
    with ThreadPoolExecutor(max_workers=4) as pool: rows=list(pool.map(detail,movers.groupby("Pair")))
    return pd.DataFrame(rows),movers,pd.DataFrame(errors)

def render(pairs):
    st.subheader("Mover Reversal Intelligence | Short only")
    st.caption("Binance USDT perpetuals; daily UTC mover history reconstructed from closed candles. Structure rules are heuristic, not validated SMC signals. No orders.")
    @st.fragment(run_every=300)
    def panel():
        try: rows,hist,errors=scan(tuple(dict.fromkeys(pairs)))
        except Exception as e: st.error("Futures data unavailable: "+str(e)); return
        st.caption(f"Universe: {len(set(pairs))} | Unavailable daily data: {len(errors)} | Refresh: 5 minutes while page is open")
        if not rows.empty:
            statuses=st.multiselect("Stage",sorted(rows.Status.unique()),key="mover_stage")
            view=rows[rows.Status.isin(statuses)] if statuses else rows
            st.dataframe(view.sort_values("Score",ascending=False) if "Score" in view else view,hide_index=True)
            seen=st.session_state.setdefault("mover_seen",set())
            for _,r in rows.iterrows():
                if r.Status in ("WATCH SHORT","SHORT CANDIDATE"):
                    key=(r.Pair,r.Status,r.get("Signal candle"))
                    if key not in seen: st.toast(f"{r.Pair}: {r.Status}"); seen.add(key)
        else: st.info("No movers with available data.")
        with st.expander("Daily mover history"): st.dataframe(hist,hide_index=True)
        with st.expander("Unavailable pairs"): st.dataframe(errors,hide_index=True)
    panel()
    st.info("EVAAUSDT case study: extreme rally followed by reversal; do not short solely because of a pump. Historical replay and 180-day validation are not yet available.")
