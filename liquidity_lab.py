"""Read-only exchange research lab. No order endpoints."""
import time
import requests
import pandas as pd
import streamlit as st
from liquidity_offline import scan_offline,render_offline
from liquidity_replay import replay,performance

FRAMES=dict(zip(["1M","5M","15M","30M","1H","4H","6H","12H","1D","1W"],[60,300,900,1800,3600,14400,21600,43200,86400,604800]))
COLS=["timestamp","open","high","low","close","volume"]

@st.cache_data(ttl=300)
def candles(exchange,asset,tf):
    step=FRAMES[tf]
    interval=tf.lower()
    if exchange=="Coinbase Spot":
        base=max(x for x in (60,300,900,3600,21600,86400) if x<=step and step%x==0)
        end=int(time.time())//step*step
        rows=[]
        for j in range(min(12,(500*step//base+299)//300)):
            hi=end-j*300*base
            lo=hi-300*base
            response=requests.get(f"https://api.exchange.coinbase.com/products/{asset}-USD/candles",params={"granularity":base,"start":pd.Timestamp(lo,unit="s",tz="UTC").isoformat(),"end":pd.Timestamp(hi,unit="s",tz="UTC").isoformat()},timeout=20)
            response.raise_for_status()
            rows.extend([[int(x[0]),float(x[3]),float(x[2]),float(x[1]),float(x[4]),float(x[5])] for x in response.json() if lo<=x[0]<hi])
        raw=pd.DataFrame(rows,columns=COLS).drop_duplicates("timestamp").sort_values("timestamp")
        raw["bucket"]=(raw.timestamp//step)*step if tf!="1W" else ((raw.timestamp+259200)//step)*step-259200
        grouped=raw.groupby("bucket")
        d=grouped.agg(open=("open","first"),high=("high","max"),low=("low","min"),close=("close","last"),volume=("volume","sum"),count=("timestamp","size")).reset_index().rename(columns={"bucket":"timestamp"})
        return d[(d["count"]==step//base)&(d.timestamp+step<=int(time.time()))][COLS].tail(500).reset_index(drop=True)
    elif exchange=="Binance Spot":
        response=requests.get("https://api.binance.com/api/v3/klines",params={"symbol":asset+"USDT","interval":interval,"limit":500},timeout=20)
        response.raise_for_status()
        rows=[[int(x[0])//1000,*map(float,x[1:6])] for x in response.json()]
    else:
        response=requests.get("https://api.bybit.com/v5/market/kline",params={"category":"spot","symbol":asset+"USDT","interval":str(step//60) if step<86400 else {"1D":"D","1W":"W"}[tf],"limit":500},timeout=20)
        response.raise_for_status()
        payload=response.json()
        if payload.get("retCode")!=0: raise ValueError(payload.get("retMsg","Exchange error"))
        rows=[[int(x[0])//1000,*map(float,x[1:6])] for x in payload["result"]["list"]]
    d=pd.DataFrame(rows,columns=COLS)
    return d[d.timestamp+step<=int(time.time())].sort_values("timestamp").reset_index(drop=True)

st.title("Cherry Strategies — Liquidity Intelligence")
st.caption("Read-only historical market data · isolated replay · no orders")
source=st.radio("Data source",["Coinbase Spot","Binance Spot","Bybit Spot","CSV"],horizontal=True)
asset=st.selectbox("Asset",["BTC","ETH","SOL","ZEC"])
tf=st.selectbox("Timeframe",list(FRAMES),index=4)
step=FRAMES[tf]
upload=st.file_uploader("Historical OHLCV CSV",type="csv") if source=="CSV" else None
key=(source,asset,tf)
if st.button("Load market chart",disabled=source=="CSV" and upload is None):
    st.session_state.pop("lab_result",None)
    st.session_state.pop("lab_candles",None)
    try:
        with st.spinner("Downloading candles only"):
            d=pd.read_csv(upload) if source=="CSV" else candles(source,asset,tf)
            d=d[COLS].apply(pd.to_numeric,errors="raise").sort_values("timestamp").reset_index(drop=True)
            if d.isna().any().any() or d.timestamp.duplicated().any() or (d.timestamp.diff().dropna()!=step).any():
                raise ValueError("Missing, duplicate or non-contiguous bars")
            if len(d)<100: raise ValueError("At least 100 closed bars required")
            st.session_state["lab_candles"]=(key,d)
    except Exception as e:
        st.error(f"Market data failed: {e}")
if "lab_candles" in st.session_state and st.session_state["lab_candles"][0]==key:
    d=st.session_state["lab_candles"][1]
    st.caption(f"{source} · {asset} · {tf} · {len(d)} candles")
    st.line_chart(d.assign(time=pd.to_datetime(d.timestamp,unit="s",utc=True)).set_index("time").close)
    mode=st.radio("Research mode",["Latest closed candle","Quick replay (20 candles)","Full historical replay"])
    if st.button("Evaluate strategies"):
        st.session_state.pop("lab_result",None)
        try:
            with st.spinner("Loading daily and weekly context"):
                daily=weekly=None
                if source!="CSV":
                    daily=candles(source,asset,"1D").assign(close_time=lambda x:x.timestamp+86400)
                    weekly=candles(source,asset,"1W").assign(close_time=lambda x:x.timestamp+604800)
            indices=list(range(max(99,len(d)-({"Latest closed candle":1,"Quick replay (20 candles)":20,"Full historical replay":len(d)}[mode])),len(d)))
            progress=st.progress(0)
            rows=[]
            for n,i in enumerate(indices,1):
                rows.extend(scan_offline(d.iloc[max(0,i-499):i+1],step=step,signal_close=int(d.timestamp.iloc[i])+step,daily=daily,weekly=weekly))
                progress.progress(n/len(indices),text=f"Evaluated {n}/{len(indices)} candles")
            st.session_state["lab_result"]=(key,mode,rows,replay(d,rows,step))
        except Exception as e:
            st.error(f"Research run failed: {e}")
    if "lab_result" in st.session_state:
        k,m,rows,trades=st.session_state["lab_result"]
        if k==key and m==mode:
            render_offline(rows)
            st.subheader("Independent historical performance")
            st.dataframe(performance(trades),use_container_width=True)
            st.dataframe(pd.DataFrame(trades),use_container_width=True)
