"""Read-only futures context; descriptive labels, not trade signals."""
import math
import time
import requests
import streamlit as st
from futures_market_intelligence import BASE

@st.cache_data(ttl=300,max_entries=64,show_spinner=False)
def history(symbol):
    if not symbol.endswith("USDT") or not symbol.isalnum():
        raise ValueError("Invalid futures symbol")
    result={"funding":[], "open_interest":[], "errors":{}}
    for key,path,params,stamp,value in (
        ("funding","/fapi/v1/fundingRate",{"limit":30},"fundingTime","fundingRate"),
        ("open_interest","/futures/data/openInterestHist",{"period":"1h","limit":25},"timestamp","sumOpenInterest"),
    ):
        try:
            r=requests.get(BASE+path,params=dict(params,symbol=symbol),timeout=8)
            r.raise_for_status()
            rows=r.json()
            points={}
            for row in rows:
                if row.get("symbol")!=symbol: raise ValueError("Wrong symbol")
                t=int(row[stamp]); v=float(row[value])
                if not math.isfinite(v) or t>time.time()*1000 or (key=="open_interest" and v<0):
                    raise ValueError("Invalid observation")
                points[t]=v
            result[key]=sorted(points.items())
        except (requests.RequestException,ValueError,TypeError,KeyError) as exc:
            result["errors"][key]=type(exc).__name__
    return result

def context(data, price_change_pct=None):
    funding=data["funding"]
    oi=data["open_interest"]
    now=time.time()*1000
    change=None
    if len(oi)>=2 and now-oi[-1][0]<=7200000 and oi[0][1]>0 and all(b[0]-a[0]==3600000 for a,b in zip(oi,oi[1:])):
        change=100*(oi[-1][1]/oi[0][1]-1)
    label="Insufficient aligned data"
    if change is not None and price_change_pct is not None and math.isfinite(price_change_pct):
        label=("Price and OI rising" if price_change_pct>0 and change>0 else
               "Price falling, OI rising" if price_change_pct<0 and change>0 else
               "OI declining" if change<0 else "Mixed or flat")
    return {"latest_settled_funding":funding[-1][1] if funding else None,
            "oi_change_pct":change,"oi_window_hours":(oi[-1][0]-oi[0][0])/3600000 if change is not None else None,
            "context":label}
