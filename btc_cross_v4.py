"""Cross-market research. Missing inputs never become signals."""
import numpy as np
import pandas as pd
import requests
import streamlit as st
from plotly.subplots import make_subplots
import plotly.graph_objects as go

@st.cache_data(ttl=3600,show_spinner=False)
def supply(asset):
    r=requests.get("https://stablecoins.llama.fi/stablecoincharts/all",params={"stablecoin":asset},timeout=20)
    r.raise_for_status()
    rows=r.json()
    s=pd.Series({pd.to_datetime(int(a["date"]),unit="s").normalize():float(a["totalCirculating"]["peggedUSD"]) for a in rows if "peggedUSD" in a["totalCirculating"]}).sort_index()
    return s.where(s>0)

def daily(s):
    s=s.copy()
    s.index=pd.to_datetime(s.index,utc=True).tz_localize(None).normalize()
    return s.groupby(level=0).last().sort_index()

@st.cache_data(ttl=900,show_spinner=False)
def live_dominance():
    errors=[]
    for provider in ("CoinGecko","CoinPaprika"):
        try:
            if provider=="CoinGecko":
                r=requests.get("https://api.coingecko.com/api/v3/global",timeout=12); r.raise_for_status()
                a=r.json()["data"]; u=float(a["market_cap_percentage"]["usdt"]); b=float(a["market_cap_percentage"]["btc"]); stamp=pd.to_datetime(a["updated_at"],unit="s",utc=True)
            else:
                r=requests.get("https://api.coinpaprika.com/v1/global",timeout=12); r.raise_for_status(); a=r.json()
                r=requests.get("https://api.coinpaprika.com/v1/tickers/usdt-tether",timeout=12); r.raise_for_status(); t=r.json()
                u=100*float(t["quotes"]["USD"]["market_cap"])/float(a["market_cap_usd"]); b=float(a["bitcoin_dominance_percentage"]); stamp=min(pd.to_datetime(a["last_updated"],unit="s",utc=True),pd.to_datetime(t["last_updated"],utc=True))
            if not (0<u<100 and 0<b<100 and u+b<=100): raise ValueError("Invalid dominance")
            if abs((pd.Timestamp.now(tz="UTC")-stamp).total_seconds())>86400: raise ValueError("Stale snapshot")
            return u,b,stamp,provider
        except Exception as e: errors.append(provider+": "+str(e))
    raise ValueError("; ".join(errors))

def visual_widgets(x,live):
    st.subheader("Liquidity and dominance monitor")
    cols=st.columns(2)
    for i,k in enumerate(["USDT supply","USDC supply","USDT.D","BTC.D"]):
        with cols[i%2]:
            h=x[k].dropna()
            dom=k.endswith(".D")
            v=live[0 if k=="USDT.D" else 1] if dom and live is not None else (h.iloc[-1] if len(h) else np.nan)
            fmt=lambda a: f"{a:.2f}%" if dom else f"${a/1e9:.2f}B"
            st.metric(k,fmt(v) if pd.notna(v) else "Unavailable",help="Share of total crypto capitalization, not cash flows." if dom else "Circulating dollar-linked token units, not proof of BTC purchases.")
            if len(h):
                st.caption("Historical data through "+str(h.index[-1].date()))
                fig=go.Figure(go.Scatter(x=h.tail(90).index,y=h.tail(90),mode="lines",fill="tozeroy",hovertemplate="%{x|%Y-%m-%d}: %{y:,.2f}<extra></extra>"))
                fig.update_layout(height=130,margin=dict(l=5,r=5,t=5,b=5),xaxis_visible=False,yaxis_visible=False)
                st.plotly_chart(fig,use_container_width=True,key="v41_spark_"+k)
                prior=h.get(h.index[-1]-pd.Timedelta(days=30),np.nan)
                if pd.notna(prior) and prior>0:
                    st.caption(f"Historical 30-day change: {h.iloc[-1]-prior:+.2f} percentage points" if dom else f"Historical 30-day growth: {h.iloc[-1]/prior-1:+.2%}")
                if len(h)>=90:
                    # Use historical observation only, not a potentially different provider snapshot.
                    rank=100*(h<=h.iloc[-1]).mean()
                    g=go.Figure(go.Indicator(mode="gauge+number",value=rank,number={"suffix":"%"},title={"text":"Historical percentile"},gauge={"axis":{"range":[0,100]}}))
                    g.update_layout(height=175,margin=dict(l=20,r=20,t=40,b=10))
                    st.plotly_chart(g,use_container_width=True,key="v41_rank_"+k)
                    st.caption(f"Rank among {len(h)} available daily observations; not a reversal probability.")
            else: st.caption("Historical series unavailable; no sparkline or percentile fabricated.")
    p=x.BTC; u=x["USDT.D"]
    peak=p.cummax().iloc[-1]; date=p.idxmax()
    st.subheader("BTC record recovery tracker")
    a,b,c=st.columns(3)
    a.metric("Observed record close",f"${peak:,.0f}",help="Highest close in available history, not necessarily lifetime ATH.")
    b.metric("Decline from record",f"{1-p.iloc[-1]/peak:.1%}")
    c.metric("Gain needed to reclaim",f"{peak/p.iloc[-1]-1:.1%}")
    st.caption(f"Record date: {date.date()} | {(p.index[-1]-date).days} days elapsed")
    st.subheader("Divergence and reversal monitor")
    low=p.shift(1).rolling(30).min(); high=p.shift(1).rolling(30).max()
    uh=u.shift(1).rolling(30).max(); ul=u.shift(1).rolling(30).min()
    valid=u.notna()&uh.notna()&ul.notna()&low.notna()&high.notna()
    bottom=(p<low)&(u<uh)&valid; top=(p>high)&(u>ul)&valid
    fig=make_subplots(rows=2,cols=1,shared_xaxes=True,subplot_titles=["BTC close","USDT dominance"])
    fig.add_trace(go.Scatter(x=p.tail(365).index,y=p.tail(365),name="BTC"),row=1,col=1)
    fig.add_trace(go.Scatter(x=u.tail(365).index,y=u.tail(365),name="USDT.D"),row=2,col=1)
    for label,mask,color in [("Bottom proxy",bottom,"green"),("Top proxy",top,"red")]:
        z=p.tail(365)[mask.reindex(p.tail(365).index)]
        fig.add_trace(go.Scatter(x=z.index,y=z,mode="markers",name=label,marker={"color":color,"size":8}),row=1,col=1)
    fig.update_layout(height=420,hovermode="x unified")
    st.plotly_chart(fig,use_container_width=True,key="v41_div")
    st.caption("30-day non-confirmation proxies, not confirmed swing divergence. Missing dominance prevents detection.")
    fg=x["Fear & Greed"]; liq=x["Stablecoin supply"]
    checks=[("Extreme fear",fg.iloc[-1],lambda v:v<25),("Deep record drawdown",1-p.iloc[-1]/peak,lambda v:v>.5),("Dominance falling over 7 days",u.diff(7).iloc[-1],lambda v:v<0),("BTC above prior 30-day resistance",p.iloc[-1]-high.iloc[-1],lambda v:v>0),("Stablecoin supply expanding over 30 days",liq.diff(30).iloc[-1],lambda v:v>0)]
    for label,v,fn in checks: st.write(label+": "+("Unavailable" if pd.isna(v) else "Detected" if fn(v) else "Not detected"))
    st.caption("Independent observations, not a validated entry rule or probability. Retest confirmation is not implemented here.")
    rows=[]
    for label,mask in [("Bottom proxy",bottom),("Top proxy",top)]:
        mask=mask&~mask.shift(1,fill_value=False)
        for h in (7,30,90,180):
            future=p.reindex(p.index+pd.Timedelta(days=h)).to_numpy()
            returns=pd.Series(future,index=p.index)/p-1
            v=returns[mask].dropna()
            rows.append({"Event":label,"Days":h,"Observations":len(v),"Median BTC return %":100*v.median() if len(v)>=10 else np.nan})
    st.dataframe(pd.DataFrame(rows),hide_index=True)
    st.caption("Descriptive same-close event comparison; overlapping horizons possible. Median withheld below ten observations.")

def render(d):
    st.subheader("Cross-Market Visual Intelligence V4.1")
    st.caption("Compare Bitcoin with stablecoin liquidity. Supply growth is not proof of buying demand.")
    x=pd.DataFrame({"BTC":daily(d.close)})
    for name,asset in [("USDT supply",1),("USDC supply",2)]:
        try: x[name]=daily(supply(asset)).reindex(x.index)
        except Exception as e: st.warning(name+" unavailable: "+str(e)); x[name]=np.nan
    # Optional historical market-cap dataset: never substitute stablecoin market share for crypto dominance.
    with st.expander("Historical dominance data"):
        st.write("Upload daily UTC market capitalizations in USD from a trusted provider. Required CSV columns: date,total_cap,btc_cap,usdt_cap. The total must cover the whole crypto market.")
        upload=st.file_uploader("Market capitalization history CSV",type="csv",key="cross_v4_caps")
        if upload:
            try:
                z=pd.read_csv(upload)
                z.index=pd.to_datetime(z.pop("date"),utc=True).dt.tz_localize(None).dt.normalize()
                z=z[["total_cap","btc_cap","usdt_cap"]].apply(pd.to_numeric,errors="raise")
                if z.index.has_duplicates or not (z>0).all().all() or not (z.btc_cap+z.usdt_cap<=z.total_cap).all(): raise ValueError("Invalid market caps or duplicate dates")
                x["USDT.D"]=(100*z.usdt_cap/z.total_cap).reindex(x.index)
                x["BTC.D"]=(100*z.btc_cap/z.total_cap).reindex(x.index)
                st.caption("User-supplied data; provenance and coverage not independently verified.")
            except Exception as e: st.warning(str(e))
    for k in ("USDT.D","BTC.D"):
        if k not in x: x[k]=np.nan
    try:
        from btc_dashboard import sentiment
        f=sentiment().set_index("date").value
        x["Fear & Greed"]=daily(f).reindex(x.index)
    except Exception: x["Fear & Greed"]=np.nan
    x["Stablecoin supply"]=x["USDT supply"]+x["USDC supply"]
    x["BTC drawdown"]=1-x.BTC/x.BTC.cummax()
    # External observations lagged one calendar day for research signals.
    y=x.copy()
    for k in x.columns:
        if k not in ("BTC","BTC drawdown"): y[k]=x[k].shift(1)
    p=y.BTC; u=y["USDT.D"]; liq=y["Stablecoin supply"]; fg=y["Fear & Greed"]
    change=y.pct_change(30,fill_method=None)
    live=None
    try: live=live_dominance()
    except Exception as e: st.warning("Live dominance unavailable: "+str(e))
    visual_widgets(x,live)
    if live is not None: st.caption(f"Live dominance: {live[3]} | {live[2]} UTC. Snapshot is not inserted into historical backtests.")
    b=change.BTC.iloc[-1]; l=change["Stablecoin supply"].iloc[-1]; t=change["USDT.D"].iloc[-1]
    regime=("Partial assessment: BTC "+("rising" if b>0 else "falling" if b<0 else "flat")+"; stablecoin supply "+("expanding" if l>0 else "contracting" if l<0 else "flat")+"; historical dominance missing") if pd.isna(t) and pd.notna(b) and pd.notna(l) else "Insufficient cross-market data" if any(pd.isna(v) for v in (b,l,t)) else "Expansion candidate" if b>0 and l>0 and t<0 else "Defensive contraction candidate" if b<0 and t>0 else "Mixed / transition"
    st.write("**Market condition:** "+regime)
    days=st.selectbox("Cross-market chart history",[90,365,730,2000],index=1,key="cross_v4_days")
    keys=[k for k in ["BTC","USDT.D","BTC.D","USDT supply","USDC supply","Fear & Greed"] if x[k].notna().any()]
    fig=make_subplots(rows=len(keys),cols=1,shared_xaxes=True,subplot_titles=keys)
    for i,k in enumerate(keys,1):
        fig.add_trace(go.Scatter(x=x.index[-days:],y=x[k].tail(days),name=k),row=i,col=1)
    fig.update_layout(height=190*len(keys),hovermode="x unified",showlegend=False)
    st.plotly_chart(fig,use_container_width=True)
    with st.expander("Historical extremes and reversals"):
        events=[]
        for k in ["BTC","USDT.D","BTC.D"]:
            v=y[k]; high=v.shift(1).rolling(365,min_periods=365).max()
            ath=v.shift(1).cummax()
            for label,signal in [("Observed record high",v>ath),("365-day high reversal",(v.shift(1)>=high.shift(1))&(v<v.shift(1)))]:
                signal=signal&~signal.shift(1,fill_value=False)
                for date in signal[signal].index:
                    row={"Series":k,"Event":label,"Date":date,"Value":v.loc[date],"BTC close":p.loc[date]}
                    for h in (7,30,90,180): row[f"{h}D BTC return %"]=100*(p.get(date+pd.Timedelta(days=h),np.nan)/p.loc[date]-1)
                    events.append(row)
        st.dataframe(pd.DataFrame(events),hide_index=True)
        st.caption("Record means highest in available history, not necessarily lifetime ATH. Forward returns are descriptive.")
    with st.expander("Correlation and lead-lag research"):
        n=st.selectbox("Window days",[30,90,180,365],index=2,key="cross_v4_corr")
        ret=y[keys].pct_change(fill_method=None).replace([np.inf,-np.inf],np.nan)
        ret=ret.tail(n)
        st.dataframe(ret.corr(min_periods=max(20,n//2)),hide_index=False)
        rows=[]
        for k in keys:
            if k=="BTC": continue
            for lag in (0,7,14,30):
                a=pd.concat([ret[k].shift(lag),ret.BTC],axis=1).dropna()
                rows.append({"Series":k,"Lead days":lag,"N":len(a),"Correlation":a.iloc[:,0].corr(a.iloc[:,1]) if len(a)>=20 else np.nan})
        st.dataframe(pd.DataFrame(rows),hide_index=True)
        st.caption("Positive lead means earlier indicator changes compared with later BTC changes. Correlation is not causation or predictive validation.")
    with st.expander("Top and bottom research models"):
        ph=p.shift(1).rolling(30).max(); pl=p.shift(1).rolling(30).min()
        uh=u.shift(1).rolling(30).max(); ul=u.shift(1).rolling(30).min()
        up=p>ph; down=p<pl
        ur=u<u.shift(7); uf=u>u.shift(7)
        grow=change["Stablecoin supply"]>0
        shrink=change["Stablecoin supply"]<0
        deep=y["BTC drawdown"]>.5
        models=[
            ("Bottom: fear + dominance reversal",(fg<25)&ur,fg.notna()&u.shift(7).notna()&u.notna(),1),
            ("Bottom: divergence proxy",(p<pl)&(u<uh),pl.notna()&uh.notna()&u.notna(),1),
            ("Bottom: deep drawdown + supply growth",deep&grow,change["Stablecoin supply"].notna(),1),
            ("Bottom: deep drawdown + breakout",deep&up,ph.notna(),1),
            ("Bottom: dominance decline + recovery",ur&up&(fg>fg.shift(7)),u.notna()&u.shift(7).notna()&ph.notna()&fg.notna()&fg.shift(7).notna(),1),
            ("Top: greed + breakdown",(fg>75)&down,fg.notna()&pl.notna(),-1),
            ("Top: BTC record + dominance rise",(p>p.shift(1).cummax())&uf,u.notna()&u.shift(7).notna(),-1),
            ("Top: BTC high + BTC dominance rise",up&(change["BTC.D"]>0),ph.notna()&change["BTC.D"].notna(),-1),
            ("Top: elevated price + breakdown",(p>p.rolling(200).mean())&down,pl.notna()&p.rolling(200).mean().notna(),-1),
            ("Top: supply contraction + breakdown",shrink&down,change["Stablecoin supply"].notna()&pl.notna(),-1)]
        rows=[]
        for name,sig,valid,side in models:
            sig=sig&valid
            for h in (30,90,180):
                vals=[]; adverse=[]; last=-h
                for i in range(int(len(x)*.7),len(x)-h):
                    if sig.iloc[i] and i-last>=h:
                        entry=float(d.open.reindex(x.index).iloc[i+1])
                        if not np.isfinite(entry) or entry<=0: continue
                        vals.append(side*(p.iloc[i+h]/entry-1))
                        adverse.append(min(side*(p.iloc[i+1:i+h+1]/entry-1)))
                        last=i
                rows.append({"Model":name,"Days":h,"N":len(vals),"Median directional return %":100*np.median(vals) if len(vals)>=10 else np.nan,"Directional hit %":100*np.mean(np.array(vals)>0) if len(vals)>=10 else np.nan,"Worst close excursion %":100*min(adverse) if adverse else np.nan,"Latest":"Unavailable" if not valid.iloc[-1] else "Condition met" if sig.iloc[-1] else "Wait"})
        st.dataframe(pd.DataFrame(rows),hide_index=True)
        st.caption("Experimental proxies, not the full on-chain models. Final 30% chronological sample, next open, nonoverlapping observations per model/horizon. Top signals measure subsequent downside, not executable short returns. Rates withheld below ten observations.")
    st.markdown("[DefiLlama supply methodology and API](https://api-docs.defillama.com/) · [Alternative.me sentiment](https://alternative.me/crypto/fear-and-greed-index/)")
