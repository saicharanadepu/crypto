"""Research candidates, not validated trading signals."""
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from btc_reversal import candles, detect

NAMES=["Trendline","Fibonacci","Volume profile proxy","Pitchfork","Gann Box & Fan","Classical patterns","Triangle compression","Elliott Wave","Daily range","SMC liquidity"]

def analyze(d):
    d=d.reset_index(drop=True)
    c=float(d.close.iloc[-1]); prev=float(d.close.iloc[-2])
    atr=float(pd.concat([d.high-d.low,(d.high-d.close.shift()).abs(),(d.low-d.close.shift()).abs()],axis=1).max(axis=1).tail(14).mean())
    out={}
    def add(name,levels,side=0,reason="",lines=None):
        out[name]={"levels":levels,"side":side,"reason":reason,"lines":lines or []}
        if side and atr>0:
            stop=c-side*atr*1.5
            out[name].update(entry=c,stop=stop,target=c+side*atr*3)
    h=d.high.to_numpy(); l=d.low.to_numpy()
    piv=[]
    for i in range(3,len(d)-4):
        if h[i]>max(h[i-3:i]) and h[i]>max(h[i+1:i+4]): piv.append((i,h[i],1))
        elif l[i]<min(l[i-3:i]) and l[i]<min(l[i+1:i+4]): piv.append((i,l[i],-1))
    highs=[p for p in piv if p[2]==1]; lows=[p for p in piv if p[2]==-1]
    if len(highs)>=2 and len(lows)>=2:
        def project(p):
            a,b=p[-2:]; slope=(b[1]-a[1])/(b[0]-a[0])
            return b[1]+slope*(len(d)-1-b[0]),slope,[(a[0],a[1]),(len(d)-1,b[1]+slope*(len(d)-1-b[0]))]
        top,ts,tl=project(highs); bot,bs,bl=project(lows)
        side=1 if prev<=top-ts and c>top else -1 if prev>=bot-bs and c<bot else 0
        add("Trendline",{},side,"Close crossing projected confirmed pivots; retest not required in prototype",[tl,bl])
        vol=float(d.volume.iloc[-1]/max(d.volume.iloc[-21:-1].mean(),1e-12))
        add("Triangle compression",{},side if ts<0<bs and top>bot and vol>=1.2 else 0,"Converging pivot lines; breakout RVOL >= 1.2",[tl,bl])
        a,b=sorted([highs[-1],lows[-1]])
        delta=b[1]-a[1]; fib={str(k):b[1]-delta*k for k in (.382,.5,.618,.786)}
        level=fib["0.618"]; side=1 if delta>0 and l[-1]<=level<c and c>prev else -1 if delta<0 and h[-1]>=level>c and c<prev else 0
        add("Fibonacci",fib,side,"Confirmed swing 0.618 rejection")
    hist=d.iloc[-121:-1]
    bins=np.linspace(hist.low.min(),hist.high.max(),25)
    if bins[-1]>bins[0]:
        weights,_=np.histogram((hist.high+hist.low+hist.close)/3,bins=bins,weights=hist.volume)
        poc=float((bins[weights.argmax()]+bins[weights.argmax()+1])/2)
        add("Volume profile proxy",{"POC proxy":poc},0,"Candle typical-price volume approximation; not trade-level volume profile")
    prior=d.iloc[-25:-1]; hi=float(prior.high.max()); lo=float(prior.low.min())
    add("Daily range",{"Prior 24 bars high":hi,"Prior 24 bars low":lo},1 if prev<=hi<c else -1 if prev>=lo>c else 0,"Prior 24-bar breakout; equals one day only on 1H")
    for name in NAMES:
        if name not in out: add(name,{},0,"Not implemented; no signal")
    for direction in (1,-1):
        x=detect(d,direction)
        if x.get("Stage")=="RETEST" and "Reference entry" in x:
            out["SMC liquidity"]={"levels":{},"side":direction,"reason":"Single-timeframe retest; not multi-timeframe confirmation","lines":[],"entry":x["Reference entry"],"stop":x["Stop"],"target":x["TP2"]}
            break
    return out

def render():
    st.subheader("Multi-Strategy Research Lab")
    tf=st.segmented_control("Research timeframe",["1H","4H","15M"],default="1H",key="multi_strategy_tf") or "1H"
    try:
        d=candles({"1H":3600,"4H":14400,"15M":900}[tf])
        results=analyze(d)
    except Exception as e:
        st.warning("Strategy data unavailable: "+str(e)); return
    st.caption("Bitstamp BTCUSD closed candles · prototype rules · no performance ranking or validated signals")
    for start in range(0,len(NAMES),5):
        for col,name in zip(st.columns(5),NAMES[start:start+5]):
            r=results[name]
            with col:
                st.markdown("**"+name+"**")
                st.caption("Not implemented" if r["reason"].startswith("Not implemented") else "LONG candidate" if r["side"]==1 else "SHORT candidate" if r["side"]==-1 else "WAIT / context")
    name=st.selectbox("Inspect strategy",NAMES,key="multi_strategy_name")
    r=results[name]
    st.write(r["reason"])
    if r["side"]:
        for col,key in zip(st.columns(3),["entry","stop","target"]):
            col.metric(key.title(),f"${r[key]:,.2f}")
        st.caption("Illustrative research levels at signal close; generic ATR stop and 2R target except SMC. No execution.")
    dates=pd.to_datetime(d.timestamp,unit="s",utc=True)
    fig=go.Figure(go.Candlestick(x=dates,open=d.open,high=d.high,low=d.low,close=d.close))
    for label,value in r["levels"].items(): fig.add_hline(y=value,annotation_text=label)
    for line in r["lines"]: fig.add_trace(go.Scatter(x=[dates.iloc[i] for i,v in line],y=[v for i,v in line],mode="lines"))
    if r["side"]:
        for key in ("entry","stop","target"): fig.add_hline(y=r[key],annotation_text=key,line_dash="dot")
    fig.update_layout(template="plotly_dark",height=420,xaxis_rangeslider_visible=False,showlegend=False)
    st.plotly_chart(fig,use_container_width=True)
    st.caption("Backtesting, walk-forward validation and remaining engines pending.")
