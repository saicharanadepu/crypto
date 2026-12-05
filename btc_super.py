"""Expanded BTC research: causal daily features and historical outcome tests."""
import numpy as np
import pandas as pd
import requests
import streamlit as st

def features(d):
    c=d.close; h=d.high; l=d.low; v=d.volume
    ma=c.rolling(200).mean(); delta=c.diff()
    up=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean()
    dn=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    rsi=100-100/(1+up/dn.replace(0,np.nan))
    macd=c.ewm(span=12,adjust=False).mean()-c.ewm(span=26,adjust=False).mean()
    rv=v/v.shift(1).rolling(20).median()
    peak=h.cummax(); draw=1-c/peak
    support=l.shift(1).rolling(20).min(); resistance=h.shift(1).rolling(20).max()
    f=pd.DataFrame({"draw":draw,"mayer":c/ma,"rsi":rsi,"vol":c.pct_change().rolling(30).std(),"momentum":c.pct_change(90)})
    signals={}
    def add(name,bull,bear,valid):
        signals[name]=pd.Series(np.where(valid,np.where(bull,1,np.where(bear,-1,0)),np.nan),index=c.index)
    add("Mayer multiple",c/ma<.8,c/ma>2.4,ma.notna())
    add("200-day trend", (c>ma)&(ma>ma.shift(20)),(c<ma)&(ma<ma.shift(20)),ma.shift(20).notna())
    weekly=c.resample("W-SUN").last().rolling(200).mean().shift(1).reindex(c.index,method="ffill")
    add("200-week valuation",c<weekly,c>weekly*3,weekly.notna())
    add("Pi Cycle overheating",c<0,c.rolling(111).mean()>=2*c.rolling(350).mean(),c.rolling(350).mean().notna())
    add("RSI extremes",rsi<30,rsi>70,rsi.notna())
    add("MACD crossover",(macd>macd.ewm(span=9,adjust=False).mean())&(macd.shift(1)<=macd.ewm(span=9,adjust=False).mean().shift(1)),(macd<macd.ewm(span=9,adjust=False).mean())&(macd.shift(1)>=macd.ewm(span=9,adjust=False).mean().shift(1)),ma.notna())
    add("20-day structure breakout",c>resistance,c<support,support.notna())
    add("Liquidity sweep proxy",(l<support)&(c>support),(h>resistance)&(c<resistance),support.notna())
    add("Volume climax proxy",(rv>2)&(c>d.open),(rv>2)&(c<d.open),rv.notna())
    add("ATH drawdown valuation",draw>.65,draw<.05,ma.notna())
    add("90-day momentum",f.momentum>.15,f.momentum<-.15,f.momentum.notna())
    add("RSI divergence proxy",(c<c.shift(20))&(rsi>rsi.shift(20)+10),(c>c.shift(20))&(rsi<rsi.shift(20)-10),rsi.shift(20).notna())
    add("Wyckoff range proxy",(l<support)&(c>support)&(rv>1.5),(h>resistance)&(c<resistance)&(rv>1.5),rv.notna()&support.notna())
    return f,pd.DataFrame(signals)

def analogs(d,f):
    rows=[]; c=d.close
    for horizon in (30,90,180,365):
        sample=f.copy(); sample["outcome"]=c.shift(-horizon)/c-1
        # fixed nonoverlapping windows, only matured outcomes
        sample=sample.iloc[::horizon].dropna()
        now=f.iloc[-1]
        if now.isna().any(): continue
        scale=sample[f.columns].std().replace(0,np.nan)
        dist=((sample[f.columns]-now)/scale).pow(2).mean(axis=1).pow(.5)
        match=sample.loc[dist[dist<=1].sort_values().index]
        n=len(match); row={"Days":horizon,"Samples":n}
        if n>=10:
            q=match.outcome.quantile([.1,.5,.9])
            row.update({"P10 price":c.iloc[-1]*(1+q.loc[.1]),"Median price":c.iloc[-1]*(1+q.loc[.5]),"P90 price":c.iloc[-1]*(1+q.loc[.9]),"Rise >5%":(match.outcome>.05).mean(),"Fall >5%":(match.outcome<-.05).mean(),"Range":match.outcome.between(-.05,.05).mean()})
        rows.append(row)
    return pd.DataFrame(rows)

def reliability(d,s):
    rows=[]
    for name in s:
        for horizon in (30,90,180,365):
            ret=d.close.shift(-horizon)/d.close-1
            # chronological holdout; no overlapping events within a strategy/horizon
            start=int(len(d)*.7); last=-horizon; results=[]
            for i in range(start,len(d)-horizon):
                val=s[name].iloc[i]
                if pd.notna(val) and val!=0 and i-last>=horizon:
                    results.append(float(val*ret.iloc[i])); last=i
            n=len(results)
            rows.append({"Strategy":name,"Days":horizon,"Holdout signals":n,"Directional hit rate":np.mean(np.array(results)>0) if n>=10 else np.nan,"Mean signed return":np.mean(results) if n>=10 else np.nan})
    return pd.DataFrame(rows)

@st.cache_data(ttl=3600,show_spinner=False)
def network():
    metrics="CapMrktCurUSD,CapRealUSD,SplyCur,HashRate,DiffMean"
    r=requests.get("https://community-api.coinmetrics.io/v4/timeseries/asset-metrics",params={"assets":"btc","metrics":metrics,"frequency":"1d","page_size":100,"start_time":(pd.Timestamp.utcnow()-pd.Timedelta(days=90)).date().isoformat()},timeout=15)
    r.raise_for_status()
    x=pd.DataFrame(r.json()["data"])
    for m in metrics.split(","): x[m]=pd.to_numeric(x[m],errors="coerce")
    x["MVRV"]=x.CapMrktCurUSD/x.CapRealUSD
    x["Realized price"]=x.CapRealUSD/x.SplyCur
    return x

def render_super(d,cycle_table=None):
    st.header("BTC Macro & Cycle Intelligence V2")
    f,s=features(d); a=f.iloc[-1]; price=float(d.close.iloc[-1]); peak=float(d.high.max())
    phase="Bear regime" if a.mayer<1 else "Above long-term trend"
    if a.draw>.60 and a.mayer<1: phase="Deep bear / potential capitulation; bottom unconfirmed"
    report=pd.DataFrame({"Strategy":s.columns,"Signal":[("Unavailable" if pd.isna(x) else "Bullish" if x>0 else "Bearish" if x<0 else "Neutral") for x in s.iloc[-1]]})
    forecast=analogs(d,f); tests=reliability(d,s)
    from btc_dashboard import render as render_dashboard
    render_dashboard(d,f,s)
    tabs=st.tabs(["Market cycle","Top & bottom","Probability intelligence","Strategy reliability","Research report","Reversal & Entry","Super Cycle V3","Recovery Benchmarks"])
    with tabs[0]:
        cols=st.columns(3)
        cols[0].metric("Daily close",f"${price:,.0f}")
        cols[1].metric("Observed ATH",f"${peak:,.0f}")
        cols[2].metric("ATH drawdown",f"{a.draw:.1%}")
        st.write("**Cycle assessment:** "+phase)
        import plotly.express as px
        st.plotly_chart(px.line(d,x=d.index,y="close",log_y=True,labels={"close":"BTC USD","index":"Date"}),use_container_width=True)
        if cycle_table is not None: st.dataframe(cycle_table,hide_index=True)
        overlay={}
        dates=["2012-11-28","2016-07-09","2020-05-11","2024-04-20"]
        for i,start in enumerate(dates):
            end=dates[i+1] if i+1<len(dates) else None
            w=d.loc[start:] if end is None else d[(d.index>=start)&(d.index<end)]
            if len(w) and w.index[0]==pd.Timestamp(start):
                overlay[start[:4]]=pd.Series(w.close.to_numpy()/w.close.iloc[0],index=(w.index-pd.Timestamp(start)).days)
        if overlay: st.line_chart(pd.DataFrame(overlay))
        st.caption("Cycle overlay normalized to halving-day close. Current cycle is incomplete.")
    with tabs[1]:
        st.subheader("Downside and Fibonacci scenarios")
        st.dataframe(pd.DataFrame([{"ATH decline %":100*z,"Price":peak*(1-z),"Return from current %":100*(peak*(1-z)/price-1)} for z in (.60,.65,.70,.725,.75,.80,.85)]),hide_index=True)
        prior=d.loc["2022-11-01":"2023-01-01"]
        if len(prior):
            low=float(prior.low.min())
            st.dataframe(pd.DataFrame([{"Retracement":z,"Price":peak-z*(peak-low)} for z in (.382,.5,.618,.705,.786,.82,.886,1)]),hide_index=True)
        st.dataframe(report,hide_index=True)
        st.caption("Valuation evidence is not reversal confirmation. Structure and divergence are explicit proxies.")
        try:
            x=network(); last=x.iloc[-1]
            st.write({"Date":last["time"],"MVRV":last["MVRV"],"Realized price":last["Realized price"],"Hash rate":last["HashRate"],"Difficulty":last["DiffMean"]})
            st.line_chart(x.set_index("time")[["MVRV"]])
        except Exception as e: st.warning("Coin Metrics data unavailable: "+str(e))
    with tabs[2]:
        st.dataframe(forecast,hide_index=True)
        st.caption("30/90/180/365-day historical analog quantiles and frequencies. Minimum ten nonoverlapping observations; not calibrated forecasts.")
        st.download_button("Download horizon research CSV",forecast.to_csv(index=False),"btc_horizons.csv","text/csv")
    with tabs[3]:
        horizon=st.selectbox("Evaluation horizon",[30,90,180,365])
        st.dataframe(tests[tests.Days.eq(horizon)],hide_index=True)
        st.caption("Final 30% chronological holdout, nonoverlapping signals, gross directional returns only; no fees or funding. Not independently validated.")
        st.download_button("Download historical reliability CSV",tests.to_csv(index=False),"btc_reliability.csv","text/csv")
    with tabs[4]:
        st.write("**Market regime:** "+phase)
        st.write("**Bottom confirmation:** not established by valuation or halving timing alone.")
        st.write("**Invalidation:** a new low invalidates a proposed bottom; a sustained recovery requires confirmed higher highs and higher lows.")
        st.dataframe(report,hide_index=True)
        pending=["MVRV Z-score","NUPL","SOPR","RHODL","Reserve Risk","LTH MVRV","Puell Multiple","Hash Ribbons","Miner reserves","Mining cost","Funding","Open interest","Liquidation clusters","Futures basis","Options skew","Global M2","DXY","Fed policy","ETF flows","Stablecoin supply","Power-law regression","Elliott Wave","Full SMC","Monte Carlo","Calibrated ensemble"]
        with st.expander("Research coverage and unavailable strategies"):
            st.dataframe(pd.DataFrame({"Research strategy":pending,"Status":"Not implemented / verified data required"}),hide_index=True)
        st.download_button("Download strategy report CSV",report.to_csv(index=False),"btc_strategy_report.csv","text/csv")

    with tabs[5]:
        from btc_reversal import render as render_reversal
        if st.checkbox("Load intraday reversal analysis",key="btc_reversal_load"):
            render_reversal(d)

    with tabs[7]:
        from btc_recovery import render as render_recovery
        render_recovery(d)

    with tabs[6]:
        from btc_cycle_v3 import render as render_cycle_v3
        if st.checkbox("Load on-chain cycle tournament",key="btc_v3_load"):
            render_cycle_v3(d,cycle_table)
