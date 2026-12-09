"""Descriptive BTC pattern similarity; no trading execution."""
import numpy as np
import pandas as pd
from pattern_custom import fetch_range

def match(a,b):
    def shape(d):
        v=np.asarray(d.close,dtype=float)
        if len(v)<20 or not np.isfinite(v).all() or (v<=0).any():
            raise ValueError("At least 20 valid positive closed candles per range required")
        p=np.interp(np.linspace(0,1,128),np.linspace(0,1,len(v)),np.log(v/v[0]))
        return p
    x,y=shape(a),shape(b)
    nx,ny=np.linalg.norm(x),np.linalg.norm(y)
    if min(nx,ny)<1e-10: raise ValueError("Flat price path cannot be compared reliably")
    score=float(np.clip(100*(1+np.dot(x,y)/(nx*ny))/2,0,100))
    return score,100*np.expm1(x),100*np.expm1(y)

def load_pair(step,dates):
    bounds=[(int(pd.Timestamp(s,tz="UTC").timestamp()),int((pd.Timestamp(e,tz="UTC")+pd.Timedelta(days=1)).timestamp())) for s,e in dates]
    if any(b<=a for a,b in bounds): raise ValueError("Invalid date range")
    if max(a for a,b in bounds)<min(b for a,b in bounds): raise ValueError("Select non-overlapping ranges")
    errors=[]
    for market in ("futures","bybit-linear","spot"):
        try:
            a,sa=fetch_range("BTCUSDT",step,*bounds[0],market)
            b,sb=fetch_range("BTCUSDT",step,*bounds[1],market)
            if a.attrs.get("host")!=b.attrs.get("host"): raise ValueError("Different candle sources")
            return a,b,sa
        except ValueError as exc: errors.append(str(exc))
    raise ValueError("; ".join(errors))

def render():
    import streamlit as st
    import plotly.graph_objects as go
    from datetime import datetime,timezone,timedelta
    today=datetime.now(timezone.utc).date()
    st.subheader("BTC Date Range Pattern Matcher")
    st.caption("BTCUSDT · closed candles · UTC dates inclusive · similarity is not a forecast or win probability")
    frames={"15m":900,"30m":1800,"1h":3600,"4h":14400,"1d":86400}
    with st.form("btc_pattern_dates"):
        tf=st.selectbox("Timeframe",list(frames),index=2)
        a,b=st.columns(2)
        s1=a.date_input("PAT1 start",today-timedelta(days=90),max_value=today-timedelta(days=1))
        e1=a.date_input("PAT1 end",today-timedelta(days=60),max_value=today-timedelta(days=1))
        s2=b.date_input("PAT2 start",today-timedelta(days=31),max_value=today-timedelta(days=1))
        e2=b.date_input("PAT2 end",today-timedelta(days=1),max_value=today-timedelta(days=1))
        run=st.form_submit_button("Compare patterns")
    if run:
        try:
            with st.spinner("Loading historical candles"):
                p,q,source=load_pair(frames[tf],[(s1,e1),(s2,e2)])
                score,x,y=match(p,q)
            st.session_state["btc_pattern_result"]=(p,q,source,score,x,y,tf)
        except Exception as exc:
            st.session_state.pop("btc_pattern_result",None)
            st.error(str(exc))
    if "btc_pattern_result" not in st.session_state: return
    p,q,source,score,x,y,tf=st.session_state["btc_pattern_result"]
    st.metric("Pattern matching",f"{score:.2f}%")
    st.caption(source+" · "+tf+" · cosine similarity of normalized log-price paths mapped to 0–100")
    for col,d,name in zip(st.columns(2),(p,q),("PAT1","PAT2")):
        fig=go.Figure(go.Candlestick(x=pd.to_datetime(d.timestamp,unit="s",utc=True),open=d.open,high=d.high,low=d.low,close=d.close))
        fig.update_layout(title=name,xaxis_rangeslider_visible=False)
        col.plotly_chart(fig,use_container_width=True)
    fig=go.Figure()
    for name,v in (("PAT1",x),("PAT2",y)):
        fig.add_scatter(x=np.linspace(0,100,len(v)),y=v,name=name,mode="lines")
    fig.update_layout(xaxis_title="Window progress (%)",yaxis_title="Return from start (%)")
    st.plotly_chart(fig,use_container_width=True)
