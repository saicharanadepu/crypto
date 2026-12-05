import time
import pandas as pd
import requests
import streamlit as st
import plotly.graph_objects as go

@st.cache_data(ttl=900,show_spinner=False)
def sentiment():
    r=requests.get("https://api.alternative.me/fng/",params={"limit":0,"format":"json"},timeout=12)
    r.raise_for_status()
    x=pd.DataFrame(r.json()["data"])
    x["value"]=pd.to_numeric(x.value,errors="raise")
    x["date"]=pd.to_datetime(pd.to_numeric(x.timestamp),unit="s",utc=True)
    if x.empty or not x.value.between(0,100).all(): raise ValueError("Invalid sentiment data")
    return x.sort_values("date").drop_duplicates("date")

def extreme_history(x,d):
    q=x.copy()
    q["day"]=q.date.dt.tz_convert("UTC").dt.tz_localize(None).dt.normalize()
    q["kind"]=q.value_classification.str.strip().str.lower()
    q["group"]=(q.kind.ne(q.kind.shift())|q.day.diff().ne(pd.Timedelta(days=1))).cumsum()
    prices=d.close.copy()
    prices.index=pd.to_datetime(prices.index,utc=True).tz_localize(None).normalize()
    rows=[]
    for _,g in q.groupby("group"):
        kind=g.kind.iloc[0]
        if kind not in ("extreme fear","extreme greed"): continue
        start,end=g.day.iloc[0],g.day.iloc[-1]
        extreme=g.loc[g.value.idxmin() if kind=="extreme fear" else g.value.idxmax()]
        active=end==q.day.iloc[-1]
        base=prices.get(start,float("nan"))
        row={"Sentiment":kind.title(),"Start":start.date(),"Last reading":end.date(),"Days":len(g),"Extreme score":int(extreme.value),"Extreme date":extreme.day.date(),"BTC at start":base,"BTC at extreme":prices.get(extreme.day,float("nan")),"Status":"Latest / ongoing as of feed" if active else "Ended or interrupted"}
        for h in (7,30,90,180):
            future=prices.get(start+pd.Timedelta(days=h),float("nan"))
            row[f"{h}D return %"]=100*(future/base-1) if pd.notna(base) and base>0 else float("nan")
        rows.append(row)
    st.subheader("Historical extreme fear & greed")
    st.caption("Provider classifications; consecutive calendar days grouped. Returns measured from the first day's BTC close, not a hindsight-selected extreme. Missing or immature returns remain blank. Same-day close is a descriptive reference, not a tested execution price.")
    if not rows:
        st.info("No extreme events in available history."); return
    table=pd.DataFrame(rows).sort_values("Start",ascending=False)
    cols=st.columns(2)
    for col,kind in zip(cols,("Extreme Fear","Extreme Greed")):
        subset=table[table.Sentiment.eq(kind)]
        if len(subset):
            a=subset.iloc[0]
            col.metric("Last "+kind,str(a["Last reading"]),help="Most recent observed day with this provider classification.")
            col.caption(f"Episode extreme: {a['Extreme score']} | {a['Days']} observed days")
    choice=st.selectbox("Historical events",["Both","Extreme Fear","Extreme Greed"],key="btc_extreme_filter")
    view=table if choice=="Both" else table[table.Sentiment.eq(choice)]
    st.dataframe(view,hide_index=True,column_config={k:st.column_config.NumberColumn(k,format="%.2f") for k in ["BTC at start","BTC at extreme","7D return %","30D return %","90D return %","180D return %"]})
    summary=[]
    for kind,g in table.groupby("Sentiment"):
        for h in (7,30,90,180):
            v=g[f"{h}D return %"].dropna()
            summary.append({"Sentiment":kind,"Horizon days":h,"Completed observations":len(v),"Median return %":v.median() if len(v) else None,"Positive returns %":100*(v>0).mean() if len(v) else None})
    with st.expander("Compare historical reactions"):
        st.dataframe(pd.DataFrame(summary),hide_index=True)
        st.caption("Descriptive frequencies only; event return windows can overlap. Small samples and market regimes limit inference.")
    st.download_button("Download sentiment events",table.to_csv(index=False),"btc_sentiment_events.csv","text/csv",key="btc_extreme_csv")

def render(d,f,s):
    st.subheader("Bitcoin Market Intelligence Dashboard")
    price=float(d.close.iloc[-1]); a=f.iloc[-1]
    cols=st.columns(4)
    cols[0].metric("BTC daily close",f"${price:,.0f}",f"{d.close.pct_change().iloc[-1]:+.2%}",help="Last completed daily candle, not a live quote. The change compares two daily closes.")
    cols[1].metric("ATH drawdown",f"{a.draw:.1%}",help="Percentage lost from the highest observed price. A larger drawdown means a deeper decline, not a guaranteed bottom.")
    cols[2].metric("Daily RSI",f"{a.rsi:.1f}",help="Relative Strength Index measures momentum from 0 to 100. Below 30 suggests oversold conditions; above 70 suggests overbought conditions. Neither guarantees reversal.")
    cols[3].metric("Mayer multiple",f"{a.mayer:.2f}x",help="Price divided by its 200-day moving average. Below 1 means below long-term trend; above 1 means above it.")
    st.caption(f"Closed daily candle: {d.index[-1].date()} | Bitstamp")
    left,right=st.columns([1,2])
    with left:
        try:
            x=sentiment(); last=x.iloc[-1]; age=(pd.Timestamp.now(tz="UTC")-last.date).total_seconds()/3600
            if age>48: st.warning("Sentiment feed stale")
            delta=int(last.value-x.value.iloc[-2]) if len(x)>1 else None
            st.metric("Latest Fear & Greed",int(last.value),delta,help="Daily sentiment from 0 (extreme fear) to 100 (extreme greed). Rising values mean improving sentiment, not necessarily rising future prices.")
            st.write("**What this means:** "+("Strong pessimism; selling may continue despite potential value." if last.value<25 else "Cautious sentiment; watch for stabilization." if last.value<45 else "Mixed sentiment; no clear emotional extreme." if last.value<55 else "Optimism; watch whether price confirms demand." if last.value<75 else "Strong optimism; watch for overheating, not an automatic sell."))
            if delta is not None: st.caption("Sentiment improved since the previous reading." if delta>0 else "Sentiment weakened since the previous reading." if delta<0 else "Sentiment unchanged since the previous reading.")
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
    if x is not None:
        extreme_history(x,d)
    with st.expander("Learn: how to interpret Fear & Greed"):
        st.write("0–24: extreme fear; 25–44: fear; 45–54: mixed; 55–74: greed; 75–100: extreme greed (illustrative dashboard bands; provider classification may differ). Rising sentiment can accompany recovery or overheating. Falling sentiment can accompany a correction or capitulation. Extreme fear can persist for months; extreme greed can persist during a bull market. Compare sentiment with price structure and valuation before drawing conclusions.")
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
