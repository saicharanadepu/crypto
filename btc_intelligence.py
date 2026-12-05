"""BTC macro research. Scores are evidence, not calibrated probabilities."""
import time
import pandas as pd
import requests
import streamlit as st

HALVINGS=["2012-11-28","2016-07-09","2020-05-11","2024-04-20"]
@st.cache_data(ttl=3600,show_spinner=False)
def history():
    failures=[]
    for host in ("https://www.bitstamp.net","https://api.bitstamp.net"):
        try:
            rows=[]; end=int(time.time())
            for _ in range(7):
                r=requests.get(host+"/api/v2/ohlc/btcusd/",params={"step":86400,"limit":1000,"end":end,"exclude_current_candle":"true"},timeout=15)
                r.raise_for_status()
                batch=r.json()["data"]["ohlc"]
                if not batch: break
                rows.extend(batch)
                earliest=min(int(x["timestamp"]) for x in batch)
                if earliest>=end: break
                end=earliest-1
            d=pd.DataFrame(rows)
            d=d.rename(columns={"timestamp":"time"})
            d=d[["time","open","high","low","close","volume"]].astype(float)
            d=d[d.time+86400<=time.time()].drop_duplicates("time").sort_values("time")
            d.index=pd.to_datetime(d.time,unit="s",utc=True).dt.tz_localize(None)
            if len(d)<200 or not d.index.to_series().diff().dropna().eq(pd.Timedelta(days=1)).all(): raise ValueError("Insufficient or discontinuous daily history")
            return d,"Bitstamp BTCUSD"
        except Exception as e: failures.append(str(e))
    raise ValueError("; ".join(failures))

def cycles(d):
    out=[]
    for i,start in enumerate(HALVINGS):
        end=HALVINGS[i+1] if i+1<len(HALVINGS) else None
        w=d.loc[start:] if end is None else d[(d.index>=start)&(d.index<end)]
        if w.empty: continue
        peak=w.high.idxmax(); after=w.loc[peak:]
        low=after.low.idxmin()
        out.append({"Halving":start,"Peak date":peak.date().isoformat(),"Peak":float(w.high.max()),"Low date":low.date().isoformat(),"Low":float(after.low.min()),"Drawdown %":100*(1-after.low.min()/w.high.max()),"Days to peak":(peak-pd.Timestamp(start)).days,"Peak to low days":(low-peak).days,"Complete":bool(end and d.index.min()<=pd.Timestamp(start) and d.index.max()>=pd.Timestamp(end))})
    return pd.DataFrame(out)

def indicators(d):
    c=d.close; delta=c.diff()
    up=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean()
    down=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    rsi=100-100/(1+up/down.replace(0,float("nan")))
    return pd.DataFrame({"close":c,"ma200":c.rolling(200).mean(),"ma111":c.rolling(111).mean(),"ma350x2":2*c.rolling(350).mean(),"rsi":rsi,"rvol":d.volume/d.volume.shift(1).rolling(20).median(),"support":d.low.shift(1).rolling(20).min(),"resistance":d.high.shift(1).rolling(20).max(),"draw":1-c/d.high.cummax()})

def evidence(d):
    x=indicators(d); a=x.iloc[-1]; prev=x.iloc[-2]
    w=d.resample("W-SUN").agg({"close":"last"})
    w=w[w.index<=d.index[-1]]
    ma=w.close.rolling(200).mean().iloc[-1] if len(w)>=200 else float("nan")
    peak=d.high.idxmax(); days=(d.index[-1]-peak).days
    halving_days=(d.index[-1]-pd.Timestamp(HALVINGS[-1])).days
    hist=cycles(d); done=hist[hist.Complete] if not hist.empty else hist
    low=float(d.loc["2022-11-01":"2023-01-01"].low.min()) if d.index.min()<=pd.Timestamp("2022-11-01") else float("nan")
    high=float(d.loc["2024-04-20":].high.max())
    fib=high-.786*(high-low)
    prior=x.iloc[-31:-1]
    oldlow=prior.close.idxmin(); oldhigh=prior.close.idxmax()
    def row(name,bull,bear,detail,available=True):
        return {"Strategy":name,"Evidence":"Unavailable" if not available else "Bullish" if bull and not bear else "Bearish" if bear and not bull else "Neutral","Analysis":detail}
    return [
        row("Halving timing",False,False,f"{halving_days} days since 2024 halving; {days} days since observed ATH. Timing alone is not a signal."),
        row("Historical drawdown",False,False,f"Current ATH drawdown {a.draw:.1%}; completed cycle median {done['Drawdown %'].median():.1f}%." if len(done) else "No complete cycles available."),
        row("Fibonacci",a.close>fib and prev.close<=fib,a.close<fib and prev.close>=fib,f"0.786 level {fib:,.0f}; reclaim or loss on daily close.",pd.notna(fib)),
        row("200-week MA",a.close>ma,a.close<ma,f"200-week MA {ma:,.0f}; valuation context, not bottom confirmation.",pd.notna(ma)),
        row("Pi Cycle Top",False,a.ma111>=a.ma350x2,f"111-day MA {a.ma111:,.0f}; 2x350-day MA {a.ma350x2:,.0f}.",pd.notna(a.ma350x2)),
        row("RSI divergence proxy",a.close<prior.close.min() and a.rsi>x.loc[oldlow,"rsi"],a.close>prior.close.max() and a.rsi<x.loc[oldhigh,"rsi"],f"Daily RSI {a.rsi:.1f}; comparison with prior 30-day closing extremes."),
        row("Market structure proxy",a.close>a.resistance,a.close<a.support,f"20-day resistance {a.resistance:,.0f}; support {a.support:,.0f}. Closed-candle breakout, not full SMC."),
        row("Volume intelligence",a.rvol>2 and d.close.iloc[-1]>d.open.iloc[-1],a.rvol>2 and d.close.iloc[-1]<d.open.iloc[-1],f"Relative daily volume {a.rvol:.2f}x; directional climax proxy.",pd.notna(a.rvol)),
        row("Historical cycle returns",False,False,"Scenario multiples only; no reliable forward probability from three cycles."),
        row("Trend regime",a.close>a.ma200 and a.ma200> x.ma200.iloc[-21],a.close<a.ma200 and a.ma200<x.ma200.iloc[-21],f"200-day MA {a.ma200:,.0f}; 20-day slope confirmation.",pd.notna(x.ma200.iloc[-21]))
    ]

def frequencies(d):
    x=indicators(d)
    # Non-overlapping monthly observations; outcomes only when 30 days have elapsed.
    x["forward"]=x.close.shift(-30)/x.close-1
    a=x.iloc[-1]
    sample=x.iloc[::30].dropna(subset=["forward","ma200","rsi"])
    match=sample[(sample.draw.sub(a.draw).abs()<=.10)&((sample.close>sample.ma200)==(a.close>a.ma200))]
    n=len(match)
    return n, int((match.forward>.05).sum()),int((match.forward<-.05).sum())

def render():
    st.subheader("BTC Intelligence | Halving & Macro Cycles")
    st.caption("Historical research, closed daily candles. Evidence scores are not trade probabilities. No automatic orders.")
    try:
        with st.spinner("Loading cached Bitcoin history..."): d,source=history()
    except Exception as e:
        st.error("BTC history unavailable: "+str(e)); return
    st.caption(f"{source} | {d.index.min().date()} to {d.index.max().date()} | USD")
    peak=float(d.high.max()); price=float(d.close.iloc[-1])
    a,b,c=st.columns(3)
    a.metric("Last daily close",f"${price:,.0f}")
    b.metric("Observed ATH",f"${peak:,.0f}")
    c.metric("ATH drawdown",f"{100*(1-price/peak):.1f}%")
    st.line_chart(d.close)
    st.subheader("Halving cycle report")
    st.dataframe(cycles(d),hide_index=True)
    st.caption("Incomplete cycles show observed lows, not confirmed bottoms. Cycles are bounded by halving dates.")
    st.subheader("Ten-strategy intelligence")
    report=pd.DataFrame(evidence(d))
    st.dataframe(report,hide_index=True,use_container_width=True)
    available=report[report.Evidence!="Unavailable"]
    a,b,c=st.columns(3)
    for col,label in zip((a,b,c),("Bullish","Bearish","Neutral")): col.metric(label+" evidence",int(available.Evidence.eq(label).sum()))
    st.subheader("Historical 30-day outcome frequencies")
    n,u,v=frequencies(d)
    if n>=10:
        a,b,c=st.columns(3)
        a.metric("Rise >5%",f"{u/n:.0%}")
        b.metric("Range ±5%",f"{(n-u-v)/n:.0%}")
        c.metric("Fall >5%",f"{v/n:.0%}")
    else: st.warning("Insufficient comparable observations for a useful frequency estimate.")
    st.caption(f"Sample: {n} non-overlapping historical observations with ATH drawdown within 10 percentage points and same 200-day MA regime. In-sample descriptive frequencies, not calibrated forecasts.")
    st.subheader("Potential bottom & next-cycle scenarios")
    drops=[.60,.65,.70,.75,.80,.85]
    st.dataframe(pd.DataFrame([{"ATH decline %":100*z,"Hypothetical bottom":peak*(1-z),"3x target":peak*(1-z)*3,"4x target":peak*(1-z)*4,"5x target":peak*(1-z)*5} for z in drops]),hide_index=True)
    st.caption("Multiples are assumptions, not predicted targets. Next halving expected around 2028; exact date depends on block production.")
    st.download_button("Download strategy analysis CSV",report.to_csv(index=False),"btc_strategy_report.csv","text/csv")
    from btc_super import render_super
    render_super(d)
