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

def render_super(d):
    st.header("BTC Super Intelligence V2")
    f,s=features(d); a=f.iloc[-1]; price=d.close.iloc[-1]; peak=d.high.max()
    phase="Bear regime" if a.mayer<1 else "Above long-term trend"
    if a.draw>.60 and a.mayer<1: phase="Deep bear / potential capitulation; bottom unconfirmed"
    st.write("**Cycle assessment:** "+phase)
    st.write("**Further downside:** hypothetical drawdown levels, not guaranteed support.")
    st.dataframe(pd.DataFrame([{"ATH decline":z,"Price":peak*(1-z),"Return from current":peak*(1-z)/price-1} for z in (.65,.70,.75,.80,.85)]),hide_index=True)
    st.subheader("Top and bottom evidence")
    report=pd.DataFrame({"Strategy":s.columns,"Signal":[("Unavailable" if pd.isna(x) else "Bullish" if x>0 else "Bearish" if x<0 else "Neutral") for x in s.iloc[-1]]})
    st.dataframe(report,hide_index=True)
    st.caption("Valuation and momentum signals can conflict. No combined probability is inferred from indicator counts.")
    st.subheader("30 / 90 / 180 / 365-day historical analogs")
    forecast=analogs(d,f)
    st.dataframe(forecast,hide_index=True)
    st.caption("Empirical conditional frequencies and quantiles, not calibrated predictions. Fewer than ten comparable nonoverlapping observations: withheld.")
    st.subheader("Historical strategy reliability")
    tests=reliability(d,s)
    st.dataframe(tests,hide_index=True)
    st.caption("Final 30% chronological holdout, nonoverlapping signal windows, gross directional returns only. Not executable trade P&L; no fees or funding. Rules not independently validated.")
    st.subheader("On-chain and mining")
    try:
        x=network(); last=x.iloc[-1]
        st.write({"Date":last["time"],"MVRV":last["MVRV"],"Realized price":last["Realized price"],"Hash rate":last["HashRate"],"Difficulty":last["DiffMean"]})
        st.line_chart(x.set_index("time")[["MVRV"]])
    except Exception as e: st.warning("Coin Metrics data unavailable: "+str(e))
    st.subheader("Research coverage and missing inputs")
    pending=["MVRV Z-score","NUPL","SOPR","RHODL","Reserve Risk","LTH MVRV","Puell Multiple","Hash Ribbons","Miner reserves","Mining cost","Funding","Open interest","Liquidation clusters","Futures basis","Options skew","Global M2","DXY","Fed policy","ETF flows","Stablecoin supply","Power-law regression","Elliott Wave","Full SMC","Monte Carlo","Calibrated ensemble"]
    st.dataframe(pd.DataFrame({"Research strategy":pending,"Status":"Not implemented / verified data required"}),hide_index=True)
    st.download_button("Download historical reliability CSV",tests.to_csv(index=False),"btc_reliability.csv","text/csv")
    st.download_button("Download horizon research CSV",forecast.to_csv(index=False),"btc_horizons.csv","text/csv")
