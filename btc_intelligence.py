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
                r=requests.get(host+"/api/v2/ohlc/btcusd/",params={"step":86400,"limit":1000,"start":end-999*86400,"end":end,"exclude_current_candle":"true"},timeout=15)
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

def render():
    st.subheader("BTC Macro & Cycle Intelligence")
    st.caption("Five research sections; closed daily candles, no automatic orders.")
    try:
        with st.spinner("Loading Bitcoin history..."):
            d,source=history()
    except Exception as e:
        st.error("BTC history unavailable: "+str(e))
        return
    st.caption(f"{source} | {d.index.min().date()} to {d.index.max().date()} | USD")
    from btc_super import render_super
    render_super(d,cycles(d))
