import time
import pandas as pd
import requests
import streamlit as st
import plotly.graph_objects as go

@st.cache_data(ttl=900,show_spinner=False)
def sentiment():
    r=requests.get("https://api.alternative.me/fng/",params={"limit":365,"format":"json"},timeout=12)
    r.raise_for_status()
    x=pd.DataFrame(r.json()["data"])
    x["value"]=pd.to_numeric(x.value,errors="raise")
    x["date"]=pd.to_datetime(pd.to_numeric(x.timestamp),unit="s",utc=True)
    if x.empty or not x.value.between(0,100).all(): raise ValueError("Invalid sentiment data")
    return x.sort_values("date").drop_duplicates("date")

def render(d,f,s):
    st.subheader("Bitcoin Market Intelligence Dashboard")
    price=float(d.close.iloc[-1]); a=f.iloc[-1]
    cols=st.columns(4)
    cols[0].metric("BTC daily close",f"${price:,.0f}",f"{d.close.pct_change().iloc[-1]:+.2%}")
    cols[1].metric("ATH drawdown",f"{a.draw:.1%}")
    cols[2].metric("Daily RSI",f"{a.rsi:.1f}")
    cols[3].metric("Mayer multiple",f"{a.mayer:.2f}x")
    st.caption(f"Closed daily candle: {d.index[-1].date()} | Bitstamp")
    left,right=st.columns([1,2])
    with left:
        try:
            x=sentiment(); last=x.iloc[-1]; age=(pd.Timestamp.now(tz="UTC")-last.date).total_seconds()/3600
            if age>48: st.warning("Sentiment feed stale")
            delta=int(last.value-x.value.iloc[-2]) if len(x)>1 else None
            st.metric("Latest Fear & Greed",int(last.value),delta)
            fig=go.Figure(go.Indicator(mode="gauge+number",value=last.value,title={"text":str(last.value_classification)},gauge={"axis":{"range":[0,100]},"bar":{"color":"#334155"},"steps":[{"range":[0,25],"color":"#ef4444"},{"range":[25,45],"color":"#fb923c"},{"range":[45,55],"color":"#eab308"},{"range":[55,75],"color":"#84cc16"},{"range":[75,100],"color":"#22c55e"}]}))
            fig.update_layout(height=250,margin=dict(l=25,r=25,t=45,b=15))
            st.plotly_chart(fig,use_container_width=True)
            st.caption("Alternative.me | "+str(last.date)+" | daily sentiment, not intraday")
            for days in (7,30):
                subset=x[x.date<=last.date-pd.Timedelta(days=days)]
                if len(subset): st.write(f"{days} days ago: {int(subset.value.iloc[-1])}")
        except Exception as e:
            x=None; st.warning("Fear & Greed unavailable: "+str(e))
    with right:
        if x is not None:
            days=st.selectbox("Sentiment history",[30,90,180,365],index=1,key="btc_sentiment_days")
            fig=go.Figure(go.Scatter(x=x.date.tail(days),y=x.value.tail(days),name="Fear & Greed",fill="tozeroy"))
            fig.update_yaxes(range=[0,100]); fig.add_hline(y=25,line_dash="dot"); fig.add_hline(y=75,line_dash="dot")
            fig.update_layout(height=320,title="Historical Fear & Greed")
            st.plotly_chart(fig,use_container_width=True)
    st.markdown("[Sentiment source and methodology](https://alternative.me/crypto/fear-and-greed-index/)")
    period=st.selectbox("BTC chart period",[90,180,365,730],index=2,key="btc_dash_period")
    w=d.tail(period)
    fig=go.Figure(go.Candlestick(x=w.index,open=w.open,high=w.high,low=w.low,close=w.close,name="BTC"))
    for n in (50,200):
        fig.add_scatter(x=w.index,y=d.close.rolling(n).mean().reindex(w.index),name=f"{n}D MA")
    fig.update_layout(height=480,xaxis_rangeslider_visible=False,title="BTC price and trend")
    st.plotly_chart(fig,use_container_width=True)
    latest=s.iloc[-1]
    counts=[int(latest.eq(1).sum()),int(latest.eq(-1).sum()),int(latest.eq(0).sum()),int(latest.isna().sum())]
    fig=go.Figure(go.Pie(labels=["Bullish","Bearish","Neutral","Unavailable"],values=counts,hole=.65,marker_colors=["#16a34a","#dc2626","#94a3b8","#475569"]))
    fig.update_layout(height=280,title="Technical evidence distribution")
    st.plotly_chart(fig,use_container_width=True)
    st.caption("Counts are not probabilities; indicators may be correlated.")
    with st.expander("Detailed technical evidence"):
        st.dataframe(pd.DataFrame({"Strategy":latest.index,"Signal":["Unavailable" if pd.isna(v) else "Bullish" if v>0 else "Bearish" if v<0 else "Neutral" for v in latest]}),hide_index=True)
