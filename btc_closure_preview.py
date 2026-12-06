import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from btc_closure import FRAMES, closed_periods
from btc_liquidity import zones

def render(d):
    st.subheader("BTC Closure & Liquidity Intelligence — Preview")
    st.caption("Unvalidated structural scenarios; not liquidation data or trade signals.")
    frame=st.selectbox("Closure timeframe",FRAMES,key="closure_preview_frame")
    bars=d.copy()
    bars["timestamp"]=pd.to_datetime(bars.index,utc=True).map(lambda x:int(x.timestamp()))
    now=int(pd.Timestamp.now(tz="UTC").timestamp())
    periods=closed_periods(bars,frame,now)
    if periods.empty:
        st.info("Insufficient complete candle history")
        return
    last=periods.iloc[-1]
    st.write("Last confirmed UTC closure:",last.end)
    st.metric("Confirmed close",f"${last.close:,.2f}")
    levels=zones(periods)
    fig=go.Figure(go.Candlestick(x=periods.end,open=periods.open,high=periods.high,low=periods.low,close=periods.close))
    for z in levels[:12]:
        fig.add_hrect(y0=z["low"],y1=z["high"],fillcolor="green" if z["side"]=="buy-side" else "red",opacity=.15,line_width=0)
    fig.update_layout(xaxis_rangeslider_visible=False)
    st.plotly_chart(fig,use_container_width=True)
    st.write("Conditional bullish threshold",last.high)
    st.write("Conditional bearish threshold",last.low)
    st.caption("Between thresholds: neutral. No calibrated probability available.")
    if levels: st.dataframe(pd.DataFrame(levels))
    else: st.info("No confirmed unswept structural zones in available history.")
    st.caption("Actual order book, liquidation estimates and prediction accuracy: not integrated.")
