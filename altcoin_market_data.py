import time
import math
import requests
import pandas as pd
import streamlit as st

HOSTS=("https://data-api.binance.vision","https://api.binance.com","https://api.binance.us")
FUTURES_HOST="https://fapi.binance.com"
def endpoints():
    return [(h,"/api/v3","spot") for h in HOSTS]+[(FUTURES_HOST,"/fapi/v1","futures")]

INTERVALS={60:"1m",300:"5m",900:"15m",1800:"30m",3600:"1h",14400:"4h",21600:"6h",43200:"12h",86400:"1d",604800:"1w"}

@st.cache_data(ttl=60,show_spinner=False,max_entries=256)
def candles(symbol,step):
    for host,prefix,market in endpoints():
        try:
            r=requests.get(host+prefix+"/klines",params={"symbol":symbol,"interval":INTERVALS[step],"limit":500},timeout=5)
            r.raise_for_status()
            d=pd.DataFrame([x[:6] for x in r.json()],columns=["timestamp","open","high","low","close","volume"]).astype(float)
            d.timestamp/=1000
            d=d[d.timestamp+step<=time.time()].reset_index(drop=True)
            if len(d)>=100 and d.timestamp.diff().dropna().eq(step).all() and time.time()-d.timestamp.iloc[-1]<=2*step:
                d.attrs.update(market=market,host=host)
                return d
        except (requests.RequestException,ValueError,TypeError,KeyError,IndexError): pass
    raise ValueError("Exact fresh spot or futures candles unavailable")

@st.cache_data(ttl=5,show_spinner=False,max_entries=256)
def quote(symbol):
    for host,prefix,market in endpoints():
        try:
            r=requests.get(host+prefix+"/ticker/24hr",params={"symbol":symbol},timeout=3)
            r.raise_for_status()
            d=r.json()
            p=float(d["lastPrice"])
            if math.isfinite(p) and p>0 and abs(time.time()-float(d["closeTime"])/1000)<=120: return p
        except (requests.RequestException,ValueError,TypeError,KeyError): pass
    return None
