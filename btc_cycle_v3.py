"""Macro cycle tournament. No automatic execution."""
import numpy as np
import pandas as pd
import requests
import streamlit as st

@st.cache_data(ttl=21600,show_spinner=False)
def chain():
    url="https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
    params={"assets":"btc","metrics":"CapMrktCurUSD,CapMVRVCur,SplyCur","frequency":"1d","start_time":"2010-01-01","page_size":10000}
    rows=[]
    for _ in range(30):
        r=requests.get(url,params=params,timeout=30); r.raise_for_status()
        obj=r.json(); rows.extend(obj["data"])
        url=obj.get("next_page_url"); params=None
        if not url: break
    else: raise ValueError("Pagination incomplete")
    x=pd.DataFrame(rows)
    x.index=pd.to_datetime(x.pop("time"),utc=True).dt.tz_localize(None)
    x=x.sort_index()
    if x.index.has_duplicates: raise ValueError("Duplicate on-chain dates")
    x=x[["CapMrktCurUSD","CapMVRVCur","SplyCur"]].apply(pd.to_numeric,errors="coerce")
    x=x.where(x>0)
    x["realcap"]=x.CapMrktCurUSD/x.CapMVRVCur
    x["realprice"]=x.realcap/x.SplyCur
    x["nupl"]=1-1/x.CapMVRVCur
    x["z"]=(x.CapMrktCurUSD-x.realcap)/x.CapMrktCurUSD.expanding(min_periods=365).std(ddof=0)
    return x

def rules(d,x):
    c=d.close; m=x.CapMVRVCur; z=x.z; n=x.nupl
    ma=c.rolling(200).mean()
    high=d.high.shift(1).rolling(90).max(); low=d.low.shift(1).rolling(90).min()
    dd=1-c/d.high.cummax()
    lo=m.shift(1).rolling(1460,min_periods=730).quantile(.1)
    hi=m.shift(1).rolling(1460,min_periods=730).quantile(.9)
    dates=pd.to_datetime(["2012-11-28","2016-07-09","2020-05-11","2024-04-20"])
    age=pd.Series([min([(t-h).days for h in dates if h<=t],default=-1) for t in d.index],index=d.index)
    out={}
    for v in (5,6,7): out[f"MVRV Z / {v}"]=(z<-.2,z>v,z.notna())
    for v in (.67,.70,.73): out[f"NUPL / {v}"]=(n<0,n>v,n.notna())
    out["Adaptive valuation"]=(m<lo,m>hi,m.notna()&lo.notna()&hi.notna())
    out["Cycle timing + valuation"]=((age>650)&(dd>.5)&(m<1.2),(age>350)&(age<800)&(c<low),m.notna()&low.notna()&(age>=0))
    out["Combined structure"]=((m.rolling(180).min()<1)&(c>high)&(c>ma),((m.rolling(180).max()>2)&(c<low))|(c<ma)&(c<low),m.rolling(180).count().eq(180)&ma.notna()&high.notna()&low.notna())
    return out

def simulate(d,entry,exit,valid,cost=.002):
    # Signals at close; trade next open. Unknown observations freeze position.
    cash=1.; units=0.; equity=[]; trades=[]; opened=None
    for i,t in enumerate(d.index):
        p=float(d.open.iloc[i])
        if i and valid.iloc[i-1]:
            if units==0 and entry.iloc[i-1]:
                units=cash*(1-cost)/p; cash=0.; opened=(t,p)
            elif units>0 and exit.iloc[i-1]:
                cash=units*p*(1-cost); units=0.
                trades.append({"Entry date":opened[0],"Entry":opened[1],"Exit date":t,"Exit":p,"Status":"Closed"}); opened=None
        equity.append(cash+units*float(d.close.iloc[i]))
    if opened: trades.append({"Entry date":opened[0],"Entry":opened[1],"Exit date":d.index[-1],"Exit":float(d.close.iloc[-1]),"Status":"Open marked"})
    return pd.Series(equity,index=d.index),pd.DataFrame(trades)

def stats(e):
    r=e.pct_change().dropna(); years=(e.index[-1]-e.index[0]).days/365.25
    cagr=(e.iloc[-1]/e.iloc[0])**(1/years)-1 if years>0 else np.nan
    dd=(e/e.cummax()-1).min(); vol=r.std(); downside=np.sqrt(np.mean(np.minimum(r,0)**2))
    return {"CAGR":cagr,"Sharpe":r.mean()/vol*np.sqrt(365) if vol>0 else np.nan,"Sortino":r.mean()/downside*np.sqrt(365) if downside>0 else np.nan,"Calmar":cagr/abs(dd) if dd<0 else np.nan,"Max drawdown":dd,"Final multiple":e.iloc[-1]}

def render(d,cycles=None):
    st.header("BTC Super Cycle Intelligence V3")
    st.caption("Published threshold adaptations: Grobys et al. (2026), Using on-chain data to predict Bitcoin cycles. Coin Metrics daily data; Bitstamp execution reference.")
    st.markdown("[Research paper](https://iris.unito.it/retrieve/8e104076-d79e-4df7-a1fe-1f86d7630c41/1-s2.0-S0275531926002138-main.pdf) · [Coin Metrics definitions](https://github.com/coinmetrics/docs-website/blob/master/asset-metrics/market/capmvrvcur.md)")
    try: raw=chain()
    except Exception as e: st.error("On-chain data unavailable: "+str(e)); return
    # One additional day publication buffer, no forward fill.
    x=raw.shift(1,freq="D").reindex(d.index)
    good=x[["z","nupl","realprice"]].notna().all(axis=1)
    if good.sum()<730: st.warning("Insufficient verified-source observations"); return
    start=good[good].index[0]; d=d.loc[start:]; x=x.loc[start:]
    st.caption(f"Coverage {d.index[0].date()}–{d.index[-1].date()}; missing rows {int(x.z.isna().sum())}; one-day publication buffer. Historical provider revisions not point-in-time verified.")
    a=x.iloc[-1]
    if pd.notna(a.realprice):
        st.dataframe(pd.DataFrame({"MVRV multiple":[.8,1,1.5,2.4,3.2],"Valuation USD":[a.realprice*k for k in (.8,1,1.5,2.4,3.2)]}),hide_index=True)
    st.line_chart(x[["z","nupl"]])
    if cycles is not None: st.dataframe(cycles,hide_index=True)
    models=rules(d,x); curves={}; reports=[]; logs=[]; folds=[]; captures=[]
    cost=st.number_input("Cost per side (bps)",0,200,20)/10000
    for name,(en,ex,valid) in models.items():
        e,t=simulate(d,en,ex,valid,cost); curves[name]=e
        reports.append({"Model":name,**stats(e),"Trades":len(t),"Latest":"Unavailable" if not valid.iloc[-1] else "Entry condition" if en.iloc[-1] else "Exit condition" if ex.iloc[-1] else "No new condition"})
        if len(t): logs.append(t.assign(Model=name))
        for year in range(d.index[0].year+2,d.index[-1].year+1):
            sub=e[e.index.year==year]
            if len(sub)>=365: folds.append({"Model":name,"Forward year":year,**stats(sub)})
        if cycles is not None:
            for _,row in cycles.iterrows():
                if not row["Complete"]: continue
                p=pd.Timestamp(row["Peak date"]); b=pd.Timestamp(row["Low date"])
                if p in e.index and b in e.index and b>p:
                    loss=1-d.close.loc[b]/d.close.loc[p]
                    captures.append({"Model":name,"Period":str(p.date())+" to "+str(b.date()),"Bear decline avoided":1-(1-e.loc[b]/e.loc[p])/loss if loss>0 else np.nan})
                if len(t):
                    for _,trade in t.iterrows():
                        if p>=trade["Entry date"] and p<=trade["Exit date"]:
                            captures.append({"Model":name,"Period":str(p.date()),"Exit / peak":trade["Exit"]/row["Peak"] if trade["Status"]=="Closed" else np.nan})
    benchmark=d.close/d.close.iloc[0]; curves["Buy & hold"]=benchmark
    reports.append({"Model":"Buy & hold",**stats(benchmark)})
    table=pd.DataFrame(reports)
    st.subheader("Full history tournament"); st.dataframe(table,hide_index=True)
    st.line_chart(pd.DataFrame(curves))
    st.subheader("Forward calendar-year evaluation"); st.dataframe(pd.DataFrame(folds),hide_index=True)
    st.caption("Fixed rules, carried positions; no refitting or winner selection. Calendar-year evaluation is not independent validation of published thresholds.")
    st.subheader("Cycle efficiency"); st.dataframe(pd.DataFrame(captures),hide_index=True)
    if logs: st.dataframe(pd.concat(logs),hide_index=True)
    st.warning("CVDD model unavailable: verified historical CVDD series required. Bull-market capture and entry efficiency not yet implemented. No validated winner or probability.")
    st.download_button("Download tournament",table.to_csv(index=False),"btc_v3_tournament.csv","text/csv")
