import pandas as pd
import streamlit as st
import plotly.graph_objects as go
import requests
from btc_closure import FRAMES, closed_periods
from btc_liquidity import zones

@st.cache_data(ttl=300,show_spinner=False)
def spot():
    r=requests.get("https://www.bitstamp.net/api/v2/ticker/btcusd/",timeout=8)
    r.raise_for_status()
    j=r.json()
    return float(j["last"]),pd.to_datetime(int(j["timestamp"]),unit="s",utc=True)

def render(d):
    st.subheader("BTC Closure & Liquidity Intelligence — Preview")
    frame=st.selectbox("Closure timeframe",FRAMES,key="closure_preview_frame")
    bars=d.copy()
    bars["timestamp"]=pd.to_datetime(bars.index,utc=True).map(lambda x:int(x.timestamp()))
    now=int(pd.Timestamp.now(tz="UTC").timestamp())
    periods=closed_periods(bars,frame,now)
    if periods.empty:
        st.info("Insufficient complete candle history")
        return
    last=periods.iloc[-1]
    prior=periods.iloc[-2] if len(periods)>1 else None
    bias="Insufficient history" if prior is None else "Bullish breakout" if last.close>prior.high else "Bearish breakdown" if last.close<prior.low else "Neutral / inside prior range"
    pivot=float(prior.high if bias=="Bullish breakout" else prior.low if bias=="Bearish breakdown" else last.close)
    levels=zones(periods)
    upper=sorted([z for z in levels if z["level"]>last.close],key=lambda z:z["level"])
    lower=sorted([z for z in levels if z["level"]<last.close],key=lambda z:-z["level"])
    up=upper[0] if upper else None
    down=lower[0] if lower else None
    current=None
    try:
        current,stamp=spot()
        st.metric("BTCUSD spot",f"${current:,.2f}")
        st.caption(f"Bitstamp quote UTC: {stamp}; cached up to five minutes.")
    except Exception:
        st.caption("Current spot quote unavailable; chart uses confirmed closes.")
    st.metric("Previous confirmed closure (historical)",f"${last.close:,.2f}",bias,delta_color="off")
    if current is not None:
        st.caption(f"Current spot differs from the previous confirmed closure by {100*(current/last.close-1):+.2f}%. The open period is not a confirmed signal.")
    st.caption(f"Closure UTC: {last.end}. Structural liquidity proxies, not actual liquidation orders.")
    w=periods.tail(45)
    fig=go.Figure(go.Candlestick(x=w.end,open=w.open,high=w.high,low=w.low,close=w.close,name="Confirmed candles",increasing_line_color="#12633b",decreasing_line_color="#a51d2d"))
    if current is not None and frame!="12M":
        active=bars[bars.timestamp>=int(last.end.timestamp())]
        if not active.empty:
            t=pd.Timestamp.now(tz="UTC")
            fig.add_trace(go.Candlestick(x=[t],open=[float(active.open.iloc[0])],high=[max(float(active.high.max()),current)],low=[min(float(active.low.min()),current)],close=[current],name="Developing candle (unconfirmed)",increasing_line_color="#12633b",decreasing_line_color="#a51d2d",opacity=.65))
        fig.add_scatter(x=[pd.Timestamp.now(tz="UTC")],y=[current],mode="markers+text",text=[f"${current:,.0f}"],textposition="middle right",marker=dict(color="#2563eb",size=9),name="Current spot")
    for z in [x for x in (up,down) if x]:
        fig.add_hrect(y0=z["low"],y1=z["high"],fillcolor="#12633b" if z["side"]=="buy-side" else "#a51d2d",opacity=.12,line_width=1,annotation_text=f'{z["side"]} proxy ${z["level"]:,.0f}')
    fig.add_hline(y=pivot,line_dash="dot",line_color="#475569",annotation_text=f"Retest reference ${pivot:,.0f}")
    if current is not None:
        fig.add_hline(y=current,line_color="#2563eb",annotation_text=f"Spot ${current:,.0f}")
    step=last.end-last.start
    for z,color,name in [(up,"#12633b","Conditional upside"),(down,"#a51d2d","Conditional downside")]:
        if z:
            fig.add_scatter(x=[last.end,last.end+step,last.end+2*step],y=[last.close,pivot,z["level"]],mode="lines+markers",line=dict(color=color,dash="dash"),name=name)
    fig.update_layout(template="plotly_white",height=620,xaxis_rangeslider_visible=False,yaxis=dict(side="right",tickprefix="$",tickformat=",.0f",fixedrange=False),xaxis=dict(fixedrange=False),hovermode="x unified",dragmode="pan",margin=dict(l=20,r=85,t=30,b=30),legend=dict(orientation="h"))
    st.plotly_chart(fig,use_container_width=True,config={"scrollZoom":True,"displaylogo":False})
    st.subheader("Closure analysis & conditional next move")
    st.write(f"Confirmed bias: {bias}. Retest reference: ${pivot:,.2f}.")
    st.write(f"Bullish: a confirmed hold above ${pivot:,.2f} after a retest supports an upside scenario." if bias=="Bullish breakout" else f"Bullish: a confirmed break and retest above ${last.high:,.2f} supports an upside scenario.")
    st.write(f"Bearish: a confirmed rejection below ${pivot:,.2f} after a retest supports a downside scenario." if bias=="Bearish breakdown" else f"Bearish: a confirmed break and retest below ${last.low:,.2f} supports a downside scenario.")
    st.write(f"Nearest upper structural pool: ${up['level']:,.2f}" if up else "Upper structural pool: insufficient evidence.")
    st.write(f"Nearest lower structural pool: ${down['level']:,.2f}" if down else "Lower structural pool: insufficient evidence.")
    st.write("Invalidation: a confirmed close back through the broken boundary invalidates the breakout thesis; inside-range closes remain inconclusive.")
    st.caption("Dashed paths are illustrative conditional scenarios, not timing forecasts. Retests are not guaranteed. Actual liquidation estimates, persistent predictions and historical accuracy are pending.")
    if levels: st.dataframe(pd.DataFrame(levels),use_container_width=True)
