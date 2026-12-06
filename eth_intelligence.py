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

def render(asset="ETH"):
    names={"ETH":"Ethereum","SOL":"Solana","ZEC":"Zcash","XAU":"Gold"}
    st.subheader(names[asset]+" Intelligence")
    view=st.segmented_control("Asset workspace",["Overview","Strategy lab","Performance"],default="Overview",key=asset.lower()+"_workspace") or "Overview"
    if view=="Performance":
        from btc_performance import render as render_performance
        render_performance(asset=asset)
        return
    if view!="Overview":
        st.info(view+" is awaiting asset-specific implementation and validation. Bitcoin results are not reused.")
        return
    if asset=="XAU":
        st.info("Gold requires a verified session-aware XAU/USD feed. Signals withheld until connected.")
        return
    from btc_live_view import live_dominance
    try:
        result=live_dominance()
        data=result.get("data",{})
        if result.get("status")!="ok" or not -60<=time.time()-float(data["source_time"])<=1800:
            raise ValueError("Dominance unavailable or stale")
        a,b=st.columns(2)
        a.metric("BTC dominance",f'{float(data["btc_d"]):.2f}%')
        b.metric("Non-BTC market share",f'{100-float(data["btc_d"]):.2f}%')
        st.caption("Shared crypto context · "+str(data["provider"])+" · "+pd.to_datetime(data["source_time"],unit="s",utc=True).strftime("%H:%M UTC")+" · Non-BTC share includes stablecoins; not an entry signal.")
    except (ValueError,KeyError,TypeError,requests.RequestException):
        st.caption("BTC dominance unavailable; no inferred market direction.")
    from btc_reversal import candles as reversal_candles, render as render_reversal
    try:
        daily=reversal_candles(86400,asset)
    except (requests.RequestException,ValueError,KeyError,TypeError):
        st.warning(f"{asset} daily context unavailable; reversal confirmation withheld.")
        return
    render_reversal(daily,asset=asset)
