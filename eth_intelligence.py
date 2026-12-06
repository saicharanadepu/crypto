"""Ethereum spot research workspace; no BTC data substitution."""
import time
import requests
import pandas as pd
import streamlit as st
import plotly.graph_objects as go

STEPS={"5M":300,"15M":900,"30M":1800,"1H":3600,"4H":14400}
@st.cache_data(ttl=60,show_spinner=False)
def candles(step):
    response=requests.get("https://www.bitstamp.net/api/v2/ohlc/ethusd/",params={"step":step,"limit":250,"exclude_current_candle":"true"},timeout=10)
    response.raise_for_status()
    payload=response.json()["data"]
    if payload["pair"].upper()!="ETH/USD": raise ValueError("Unexpected pair")
    d=pd.DataFrame(payload["ohlc"])
    for k in ("timestamp","open","high","low","close","volume"): d[k]=pd.to_numeric(d[k],errors="raise")
    d=d.sort_values("timestamp")
    d=d[d.timestamp+step<=time.time()]
    if len(d)<50 or not d.timestamp.diff().dropna().eq(step).all() or time.time()-d.timestamp.iloc[-1]>2*step: raise ValueError("Incomplete or stale candles")
    return d

def render():
    st.subheader("Ξ Ethereum Intelligence")
    view=st.segmented_control("Ethereum workspace",["Overview","Market & sentiment","Cycle outlook","Strategy lab","Performance"],default="Overview",key="eth_workspace") or "Overview"
    if view!="Overview":
        st.info(view+" is awaiting Ethereum-specific implementation and validation. Bitcoin results are not reused.")
        return
    tf=st.session_state.get("eth_active_tf","1H")
    for c,k in zip(st.columns(5),STEPS):
        if c.button(k,key="eth_tf_"+k,type="primary" if tf==k else "secondary",use_container_width=True):
            st.session_state["eth_active_tf"]=k
            st.rerun()
    try: d=candles(STEPS[tf])
    except (requests.RequestException,ValueError,KeyError,TypeError) as e:
        st.warning("ETH/USD source unavailable or stale. Analysis withheld.")
        return
    close=d.close.iloc[-1]
    ema20=d.close.ewm(span=20,adjust=False).mean().iloc[-1]
    ema50=d.close.ewm(span=50,adjust=False).mean().iloc[-1]
    trend="Bullish" if close>ema20>ema50 else "Bearish" if close<ema20<ema50 else "Mixed"
    cols=st.columns(4)
    cols[0].metric("ETH/USD closed price",f"${close:,.2f}")
    cols[1].metric("Trend (EMA)",trend)
    cols[2].metric("Candle change",f"{(close/d.close.iloc[-2]-1)*100:.2f}%")
    cols[3].metric("Relative volume",f"{d.volume.iloc[-1]/d.volume.iloc[-21:-1].mean():.2f}x" if d.volume.iloc[-21:-1].mean()>0 else "—")
    st.caption("Bitstamp ETH/USD spot • Last candle closed "+pd.to_datetime(d.timestamp.iloc[-1]+STEPS[tf],unit="s",utc=True).isoformat())
    fig=go.Figure(go.Candlestick(x=pd.to_datetime(d.timestamp,unit="s",utc=True),open=d.open,high=d.high,low=d.low,close=d.close))
    fig.update_layout(height=420,margin=dict(l=10,r=10,t=10,b=10),xaxis_rangeslider_visible=False)
    st.plotly_chart(fig,use_container_width=True)
    from btc_reversal import candles as reversal_candles, render as render_reversal
    try:
        daily=reversal_candles(86400,"ETH")
    except (requests.RequestException,ValueError,KeyError,TypeError):
        st.warning("ETH daily context unavailable; reversal confirmation withheld.")
        return
    render_reversal(daily,asset="ETH")
