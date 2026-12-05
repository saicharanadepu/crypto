"""Closed-candle futures mover research; no order execution."""
import time
import threading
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

def lifecycle(d,h):
    """Reconstruct a pump from closed candles, reset evidence at each new peak."""
    w=h.tail(60).reset_index(drop=True)
    peak_i=int(w.high.idxmax())
    peak=float(w.high.iloc[peak_i])
    base=float(w.low.iloc[:peak_i+1].min())
    draw=100*(1-float(w.close.iloc[-1])/peak)
    gain=100*(peak/base-1)
    age=len(w)-1-peak_i
    returns={f"{n*4}H gain %":round(100*(w.close.iloc[-1]/w.close.iloc[-1-n]-1),2) for n in (1,6,18,42) if len(w)>n}
    delta=h.close.diff()
    up=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean()
    down=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    rsi=100-100/(1+up/down.replace(0,float("nan")))
    pivots=[i for i in range(2,len(h)-2) if h.high.iloc[i]>h.high.iloc[i-2:i].max() and h.high.iloc[i]>=h.high.iloc[i+1:i+3].max()]
    divergence=False
    if len(pivots)>=2:
        i,j=pivots[-2:]
        divergence=bool(j>=len(h)-15 and h.high.iloc[j]>h.high.iloc[i] and rsi.iloc[j]<rsi.iloc[i])
    peak_abs=len(h)-len(w)+peak_i
    climax=bool(h.volume.iloc[peak_abs]>2*h.volume.iloc[max(0,peak_abs-20):peak_abs].median()) if peak_abs else False
    post=w.iloc[peak_i+1:]
    support=float(w.low.iloc[max(0,peak_i-6):peak_i].min()) if peak_i else base
    broken=bool(len(post) and (post.close<support).any())
    distribution=bool(age>=3 and draw>=5 and post.high.max()<peak)
    stage="PUMP ACTIVE"
    if draw>=45: stage="MOVE COMPLETED"
    elif age>=2 and (divergence or climax or distribution): stage="POTENTIAL TOP"
    if distribution and draw<45: stage="DISTRIBUTION"
    if broken and draw<45: stage="WATCH SHORT"
    return {"Lifecycle":stage,"Pump %":round(gain,2),"Peak price":peak,"Hours since peak":age*4,"Peak UTC":str(pd.to_datetime(w.time.iloc[peak_i],unit="ms",utc=True)),"Bearish RSI divergence":divergence,"Volume climax":climax,"Post-peak support broken":broken,"30d supply":float(d.high.tail(30).max()),**returns}

def scan(pairs):
    from providers import Router, AUTO
    router=Router(AUTO)
    errors=[]; history=[]; rows=[]; loaded={}
    try:
        info=api("/fapi/v1/exchangeInfo")
        listed={x["symbol"] for x in info["symbols"] if x["status"]=="TRADING" and x["contractType"]=="PERPETUAL" and x["quoteAsset"]=="USDT"}
        futures_error=""
    except Exception as e:
        listed=set()
        futures_error=str(e)
    def daily(p):
        try:
            d,h,source,symbol,_=router.load(p)
            return p,d,h,source,None
        except Exception as e:
            return p,None,None,None,str(e)
    with ThreadPoolExecutor(max_workers=6) as pool:
        for p,d,h,source,error in pool.map(daily,pairs):
            if error:
                errors.append({"Pair":p,"Reason":error})
                continue
            loaded[p]=(d,h,source)
            for i in range(max(1,len(d)-10),len(d)):
                history.append({"Pair":p,"Date":pd.to_datetime(d.time.iloc[i],unit="ms",utc=True).date().isoformat(),"Gain %":100*(d.close.iloc[i]/d.close.iloc[i-1]-1),"Source":source})
    hist=pd.DataFrame(history)
    if hist.empty: return pd.DataFrame(),hist,pd.DataFrame(errors)
    hist["Rank"]=hist.groupby("Date")["Gain %"].rank(method="min",ascending=False)
    movers=hist[(hist["Gain %"]>=20)|((hist.Rank<=20)&(hist["Gain %"]>0))]
    def detail(item):
        p,g=item
        d,h,source=loaded[p]
        row={"Pair":p,"First mover":g.Date.min(),"Appearances":len(g),"Max daily gain %":round(g["Gain %"].max(),2),"Source":source,"Structure timeframe":"4H spot","Futures verified":False,"Funding %":None,"OI change %":None}
        try:
            row.update(setup(h))
            row.update(lifecycle(d,h))
            if row["Lifecycle"] in ("PUMP ACTIVE","POTENTIAL TOP","DISTRIBUTION"):
                row["Status"]=row["Lifecycle"]
            elif row["Lifecycle"]=="WATCH SHORT" and row["Status"]!="SHORT CANDIDATE": row["Status"]="WATCH SHORT"
            if len(h)<60: raise ValueError("Insufficient 4H history")
            row["10d peak"]=h.high.tail(60).max()
            row["10d drawdown %"]=round(100*(1-h.close.iloc[-1]/row["10d peak"]),2)
            if row["10d drawdown %"]>=45: row["Status"]="MOVE COMPLETED"
            if p in listed:
                f=candles(p,"1h",260)
                candidate=setup(f)
                funding=api("/fapi/v1/premiumIndex",symbol=p)
                oi=api("/futures/data/openInterestHist",symbol=p,period="1h",limit=2)
                row["Funding %"]=float(funding["lastFundingRate"])*100
                row["OI change %"]=100*(float(oi[-1]["sumOpenInterest"])/float(oi[-2]["sumOpenInterest"])-1)
                row["Futures verified"]=True
                if row["Lifecycle"]=="WATCH SHORT" and candidate.get("Status")=="SHORT CANDIDATE" and row["Status"] in ("WATCH SHORT","SHORT CANDIDATE") and row["Funding %"]>=-.05 and row["OI change %"]<=10:
                    row.update(candidate)
                    row["Structure timeframe"]="1H futures / 4H spot"
                elif row["Status"]=="SHORT CANDIDATE": row["Status"]="WATCH SHORT"
            else:
                row["Reason"]=futures_error or "No verified Binance perpetual"
        except Exception as e:
            row["Reason"]=str(e)
            row["Futures verified"]=False
        if not row["Futures verified"] and row.get("Status")=="SHORT CANDIDATE": row["Status"]="WATCH SHORT"
        if row.get("Status")!="SHORT CANDIDATE":
            row.update({k:None for k in ["Entry","SL","TP1","TP2","TP3"]})
        return row
    with ThreadPoolExecutor(max_workers=4) as pool: rows=list(pool.map(detail,movers.groupby("Pair")))
    return pd.DataFrame(rows),movers,pd.DataFrame(errors)

class MoverWorker:
    def __init__(self):
        self.lock=threading.Lock()
        self.running=False
        self.result=None
        self.error=None
        self.finished=0
        self.started=0

    def refresh(self,pairs):
        with self.lock:
            if self.running or time.time()-self.finished<300: return
            self.running=True
            self.started=time.time()
        def run():
            try:
                result=scan(pairs)
                with self.lock:
                    self.result=result
                    self.error=None
            except Exception as e:
                with self.lock: self.error=str(e)
            finally:
                with self.lock:
                    self.running=False
                    self.finished=time.time()
        threading.Thread(target=run,daemon=True).start()

    def snapshot(self):
        with self.lock:
            return self.result,self.error,self.running,self.started,self.finished

@st.cache_resource
def mover_worker(pairs):
    return MoverWorker()

def render(pairs):
    st.subheader("Smart Pump Lifecycle V2 | Short only")
    st.caption("Multi-exchange spot mover discovery; futures confirmation only when accessible. Closed UTC candles; heuristic structure research. No orders.")
    universe=tuple(dict.fromkeys(pairs))
    worker=mover_worker(universe)
    @st.fragment(run_every=5)
    def panel():
        worker.refresh(universe)
        result,error,running,started,finished=worker.snapshot()
        if running:
            st.info(f"Scanning {len(universe)} pairs in background ({int(time.time()-started)} seconds). You can use other tabs.")
        if error: st.warning("Last scan failed: "+error)
        if result is None:
            st.caption("Waiting for first scan. This may take several minutes due to exchange rate limits.")
            return
        rows,hist,errors=result
        st.caption("Last completed scan: "+time.strftime("%Y-%m-%d %H:%M:%S UTC",time.gmtime(finished)))
        st.caption(f"Universe: {len(set(pairs))} | Unavailable daily data: {len(errors)} | Refresh: 5 minutes while page is open")
        if not rows.empty:
            a,b,c,d=st.columns(4)
            a.metric("Tracked movers",len(rows))
            b.metric("Potential tops",int(rows.Status.isin(["POTENTIAL TOP","DISTRIBUTION"]).sum()))
            c.metric("Watch short",int(rows.Status.eq("WATCH SHORT").sum()))
            d.metric("Short candidates",int(rows.Status.eq("SHORT CANDIDATE").sum()))
            statuses=st.multiselect("Stage",sorted(rows.Status.unique()),key="mover_stage")
            view=rows[rows.Status.isin(statuses)] if statuses else rows
            st.dataframe(view.sort_values("Score",ascending=False) if "Score" in view else view,hide_index=True)
            selected=st.selectbox("Inspect pump lifecycle",sorted(rows.Pair.unique()))
            st.dataframe(rows[rows.Pair.eq(selected)].T.rename(columns={rows[rows.Pair.eq(selected)].index[0]:"Evidence"}))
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
