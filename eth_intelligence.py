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
    if view=="Performance":
        from btc_performance import render as render_performance
        render_performance(asset="ETH")
        return
    if view!="Overview":
        st.info(view+" is awaiting Ethereum-specific implementation and validation. Bitcoin results are not reused.")
        return
    from btc_reversal import candles as reversal_candles, render as render_reversal
    try:
        daily=reversal_candles(86400,"ETH")
    except (requests.RequestException,ValueError,KeyError,TypeError):
        st.warning("ETH daily context unavailable; reversal confirmation withheld.")
        return
    render_reversal(daily,asset="ETH")
