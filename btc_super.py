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
    from btc_live_view import render as render_live
    render_live()
    import plotly.graph_objects as go
    from btc_dashboard import render as render_dashboard
    st.header("Bitcoin Cycle Research Center")
    f,s=features(d); a=f.iloc[-1]; price=float(d.close.iloc[-1])
    dates=pd.to_datetime(["2012-11-28","2016-07-09","2020-05-11","2024-04-20"])
    now=d.index[-1]; current=d.loc[dates[-1]:]
    if current.empty:
        st.warning("Current cycle history unavailable"); return
    peak_date=current.close.idxmax(); peak=float(current.close.max())
    draw=1-price/peak; age=(now-peak_date).days
    history=[]; overlay={}; peak_overlay={}
    for i,start in enumerate(dates):
        end=dates[i+1] if i+1<len(dates) else None
        w=d.loc[start:] if end is None else d[(d.index>=start)&(d.index<end)]
        if w.empty or w.index[0]!=start: continue
        p=w.close.idxmax(); b=w.loc[p:].close.idxmin()
        complete=end is not None and now>=end
        history.append({"Cycle":str(start.year),"Peak date":p,"Low date":b,"Peak":w.close.loc[p],"Low":w.close.loc[b],"Drawdown":1-w.close.loc[b]/w.close.loc[p],"Halving to peak":(p-start).days,"Peak to low":(b-p).days,"Complete":complete})
        overlay[str(start.year)]=pd.Series(w.close.to_numpy()/w.close.iloc[0],index=(w.index-start).days)
        after=w.loc[p:]; peak_overlay[str(start.year)]=pd.Series(after.close.to_numpy()/w.close.loc[p],index=(after.index-p).days)
    hist=pd.DataFrame(history); done=hist[hist.Complete] if len(hist) else hist
    phase="Below 200-day trend; recovery unconfirmed" if a.mayer<1 else "Above 200-day trend; macro reversal not established"
    st.write("**Current assessment:** "+phase)
    learn=st.checkbox("Learning mode — explain technical terms",value=True,key="btc_learning")
    if learn:
        with st.expander("Learn the key terms",expanded=False):
            glossary={"Halving":"Bitcoin mining reward is cut in half roughly every four years; new supply slows, but price is not guaranteed to rise.","Cycle peak":"Highest observed daily close in a cycle; may be exceeded later.","Drawdown":"Percentage decline from a previous high.","Support / resistance":"Areas where price previously found buying / selling pressure; either can break.","MVRV":"Market value divided by realized value, an on-chain cost-basis proxy. Below 1 suggests aggregate unrealized losses.","MVRV Z-score":"Market cap minus realized cap, scaled by historical market-cap volatility. Extreme values are valuation context.","NUPL":"Estimated net unrealized profit or loss as a share of market value.","CHoCH / BOS":"Change of character / break of structure: potential trend shift / continuation; current engine uses proxies.","FVG / OB":"Fair value gap / order block: price imbalance / candidate origin zone; neither guarantees support.","ATR / RVOL":"Average true range measures volatility; relative volume compares current volume with typical volume.","CAGR / Sharpe":"Annualized compound growth / risk-adjusted return; historical results are not promises.","Historical analog":"A previous period with similar measured conditions; not a prediction."}
            for term,meaning in glossary.items(): st.markdown(f"**{term}:** {meaning}")
    cols=st.columns(3)
    cols[0].metric("Days since halving",(now-dates[-1]).days,help="Elapsed calendar days from the 2024 mining reward reduction.")
    cols[1].metric("Days since observed peak",age,help="Days from the highest daily close in this cycle. The peak can change.")
    cols[2].metric("Close-to-close drawdown",f"{draw:.1%}",help="Loss relative to the highest daily closing price in this cycle.")
    if len(done):
        lo=int(done["Peak to low"].min()); hi=int(done["Peak to low"].max())
        st.info(f"Historical bottom timing reference: {(peak_date+pd.Timedelta(days=lo)).date()} to {(peak_date+pd.Timedelta(days=hi)).date()} ({len(done)} completed cycles). "+("Window has passed; timing does not confirm a bottom." if age>hi else "Timing is context, not a signal."))
    section=st.radio("Research view",["Market charts","Cycle outlook","Entry & exit","Strategy lab"],horizontal=True,key="btc_clean_view")
    if section=="Market charts":
        render_dashboard(d,f,s)
        return
    if section=="Cycle outlook":
        with st.expander("Cross-market intelligence V4",expanded=False):
            if st.checkbox("Load cross-market research",key="cross_v4_load"):
                from btc_cross_v4 import render as render_cross
                render_cross(d)
        st.subheader("Compare historical cycles")
        mode=st.radio("Align chart by",["Halving","Cycle peak"],horizontal=True)
        fig=go.Figure()
        for name,v in (overlay if mode=="Halving" else peak_overlay).items():
            anchor=pd.Timestamp(name+"-01-01")
            if mode=="Halving": anchor=next(t for t in dates if str(t.year)==name)
            else: anchor=hist.loc[hist.Cycle.eq(name),"Peak date"].iloc[0]
            actual_dates=anchor+pd.to_timedelta(v.index,unit="D")
            actual=d.close.reindex(actual_dates).to_numpy()
            fig.add_scatter(x=v.index,y=v.values,name=name,customdata=list(zip(actual_dates.strftime("%Y-%m-%d"),actual,100*(v.values-1))),hovertemplate="Cycle "+name+"<br>Date: %{customdata[0]}<br>Days: %{x}<br>BTC: $%{customdata[1]:,.0f}<br>Change from anchor: %{customdata[2]:+.1f}%<extra></extra>")
        fig.update_layout(yaxis_type="log",xaxis_title="Days from anchor",yaxis_title="Price multiple",height=420)
        st.plotly_chart(fig,use_container_width=True)
        st.dataframe(hist,hide_index=True)
        st.caption("Daily closes; incomplete cycle low is provisional. Peak alignment is retrospective.")
        if learn: st.info("How to read: 1.0x is the starting price; 0.4x means a 60% decline; 2.0x means a 100% gain. In halving mode the starting price is the halving-day close; in peak mode it is the cycle peak close. Hover on any line for actual price and date. Similar paths do not guarantee similar outcomes.")
        st.subheader("What could happen next?")
        levels=[.50,.60,.65,.70,.75,.80,.85]
        st.dataframe(pd.DataFrame([{"ATH drawdown":z,"Scenario price":peak*(1-z),"Change from latest":peak*(1-z)/price-1} for z in levels]),hide_index=True)
        st.caption("Conditional stress scenarios, not forecasts or support guarantees.")
        forecast=analogs(d,f)
        st.dataframe(forecast,hide_index=True)
        st.caption("Historical analogs: 30/90/180/365 days. Fewer than ten matches: withheld.")
        st.write("**Recovery scenario:** sustained reclaim of long-term trend and resistance. **Downside scenario:** renewed breakdown below prior 20-day support. **Range scenario:** neither condition persists.")
        st.write(f"20-day support: ${d.low.shift(1).rolling(20).min().iloc[-1]:,.0f} | resistance: ${d.high.shift(1).rolling(20).max().iloc[-1]:,.0f}")
        st.markdown("[Wells Fargo cycle research](https://www.wellsfargoadvisors.com/research-analysis/reports/digital-assets/bitcoin-halving-cycle.htm) · [Glassnode halving comparison](https://studio.glassnode.com/charts/197cb424-ca19-4fc4-65d7-e4eec0ef7665) · [Galaxy cycle research](https://www.galaxy.com/insights/research/bitcoin-four-year-cycle-where-is-the-bottom)")
    elif section=="Entry & exit":
        st.write("Macro timing alone does not confirm a reversal.")
        from btc_reversal import render as render_reversal
        render_reversal(d)
    else:
        from btc_cycle_v3 import render as render_cycle_v3
        render_cycle_v3(d,cycle_table)
        with st.expander("Historical recovery benchmarks"):
            from btc_recovery import render as render_recovery
            render_recovery(d)
        with st.expander("Technical reliability"):
            st.dataframe(reliability(d,s),hide_index=True)
