import pandas as pd
import requests
import streamlit as st
from pathlib import Path
URL='https://billibo6.github.io/unlockpulse/data.json'
@st.cache_data(ttl=900,show_spinner=False)
def fetch():
    r=requests.get(URL,timeout=20,headers={'Accept':'application/json'})
    r.raise_for_status()
    data=r.json()
    if not isinstance(data.get('events'),list): raise ValueError('Unexpected feed schema')
    return data
@st.cache_data(ttl=3600,show_spinner=False)
def event_prices(symbol,event):
    # Binance spot hourly candles; never substitute a different ticker.
    t=pd.Timestamp(event)
    start=int((t-pd.Timedelta(days=31)).timestamp()*1000)
    end=int(min(t+pd.Timedelta(days=31),pd.Timestamp.now(tz="UTC")).timestamp()*1000)
    if end<=start: return pd.DataFrame()
    errors=[]
    raw=None
    for host in ("https://api.binance.com","https://data-api.binance.vision"):
        try:
            candidate=[]
            cursor=start
            while cursor<end:
                r=requests.get(host+"/api/v3/klines",params={"symbol":symbol,"interval":"1h","startTime":cursor,"endTime":end,"limit":1000},timeout=15)
                r.raise_for_status()
                page=r.json()
                if not isinstance(page,list): raise ValueError("Invalid candle response")
                if not page: break
                candidate.extend(page)
                nxt=int(page[-1][0])+3600000
                if nxt<=cursor: raise ValueError("Nonadvancing candle cursor")
                cursor=nxt
                if len(page)<1000: break
            if candidate:
                raw=candidate
                break
            errors.append(f"{host}: no candles in requested window")
        except (requests.RequestException,ValueError) as exc:
            errors.append(f"{host}: {type(exc).__name__}")
    if raw is None:
        raise ValueError(f"No historical candles for {symbol}. "+"; ".join(errors)+". Check exact token identity and exchange listing; no substitute prices used.")
    d=pd.DataFrame(raw)
    return pd.DataFrame({"Time":pd.to_datetime(d[6],unit="ms",utc=True),"timestamp":pd.to_numeric(d[0])//1000,"open":pd.to_numeric(d[1]),"high":pd.to_numeric(d[2]),"low":pd.to_numeric(d[3]),"close":pd.to_numeric(d[4]),"volume":pd.to_numeric(d[5]),"Close":pd.to_numeric(d[4]),"Volume":pd.to_numeric(d[7])})
def event_study(symbol,event):
    t=pd.Timestamp(event)
    a=event_prices(symbol,t.isoformat())
    b=event_prices("BTCUSDT",t.isoformat())
    now=pd.Timestamp.now(tz="UTC")
    def price(d,when):
        if d.empty or when>now: return None
        x=d[(d.Time<=when)&(d.Time>when-pd.Timedelta(hours=2))]
        return float(x.Close.iloc[-1]) if not x.empty else None
    rows=[]
    for h in (4,12,24,48,72,168,720):
        for phase,start,end in (("Before",t-pd.Timedelta(hours=h),t),("After",t,t+pd.Timedelta(hours=h))):
            p,q=price(a,start),price(a,end)
            u,v=price(b,start),price(b,end)
            ret=100*(q/p-1) if p and q else None
            btc=100*(v/u-1) if u and v else None
            rows.append({"Phase":phase,"Hours":h,"Coin return %":ret,"BTC return %":btc,"Excess return pp":ret-btc if ret is not None and btc is not None else None})
    return pd.DataFrame(rows),a
def pattern(study):
    a=study[(study.Phase=="Before")&(study.Hours==168)]["Excess return pp"].iloc[0]
    b=study[(study.Phase=="After")&(study.Hours==168)]["Excess return pp"].iloc[0]
    if pd.isna(a) or pd.isna(b): return "Incomplete"
    if a>2 and b<-2: return "Pre-rally / post-decline"
    if a<-2 and b>2: return "Post-unlock recovery"
    if a<-2 and b<-2: return "Persistent weakness"
    if a>2 and b>2: return "Persistent strength"
    return "Mixed / limited impact"

def entry_models(prices,event):
    # Fixed event-relative windows, descriptive spot-price simulation.
    t=pd.Timestamp(event)
    if prices.empty: return []
    models=[("U01","Long",-168,0),("U02","Long",-72,0),("U03","Long",-24,0),("U04","Short",-24,24),("U05","Short",0,24),("U06","Short",24,72),("U07","Long",24,168),("U08","Long",72,168)]
    rows=[]
    now=pd.Timestamp.now(tz="UTC")
    for model,side,start,end in models:
        a=t+pd.Timedelta(hours=start); b=t+pd.Timedelta(hours=end)
        if b>now: continue
        # First completed hourly candle after each scheduled boundary.
        x=prices[(prices.Time>=a)&(prices.Time<a+pd.Timedelta(hours=1))]
        y=prices[(prices.Time>=b)&(prices.Time<b+pd.Timedelta(hours=1))&(prices.Time<=now)]
        if x.empty or y.empty: continue
        p=float(x.Close.iloc[0]); q=float(y.Close.iloc[0])
        if p<=0 or q<=0: continue
        sign=1 if side=="Long" else -1
        net=100*(sign*(q-p)/p-.0015*(1+q/p))
        rows.append({"Model":model,"Direction":side,"Entry offset h":start,"Exit offset h":end,"Entry":p,"Exit":q,"Net return %":net})
    return rows

def render(horizon,scope,search,selected_date=None):
    st.markdown('#### Unlock Pulse — public calendar')
    st.caption('Source: [Unlock Pulse](https://billibo6.github.io/unlockpulse/) · third-party schedules, not independently verified · maximum 60-day coverage.')
    if st.button('Refresh Unlock Pulse'): fetch.clear()
    try:
        data=fetch()
        st.session_state['pulse_last_good']=data
    except Exception:
        data=st.session_state.get('pulse_last_good')
        if data is None:
            st.warning('Unlock Pulse unavailable; showing unverified historical research leads only.')
            historical_report(pd.DataFrame({'Symbol':pd.Series(dtype=str),'Coin':pd.Series(dtype=str),'Unlock UTC':pd.Series(dtype='datetime64[ns, UTC]'),'Date status':pd.Series(dtype=str),'Source':pd.Series(dtype=str)}),scope,search,selected_date)
            return
        st.warning('Showing last retrieved session data; may be stale.')
    rows=[]
    for e in data['events']:
        if not isinstance(e,dict) or not e.get('sym') or not e.get('date'): continue
        docs=(e.get('verify') or {}).get('docs') or {}
        b=pd.to_numeric(e.get('B'),errors='coerce')
        rows.append({'Coin':e.get('name'),'Symbol':e['sym'],'Unlock UTC':e['date'],'Unlock USD':e.get('usd'),'Float impact %':b*100 if pd.notna(b) else None,'Strength':e.get('strength'),'Type':e.get('type'),'Recipients':str(e.get('alloc') or ''),'Date status':'Unconfirmed' if e.get('date_unconfirmed') else 'Disputed' if docs.get('match') in ('date_differs','amount_differs') else 'Provider reported','Document date':docs.get('doc_date'),'Document share of total %':docs.get('doc_pct_total'),'Source':'https://billibo6.github.io/unlockpulse/unlock/'+str(e.get('slug',''))+'.html'})
    if not rows:
        st.warning('Feed contains no usable events; coverage unknown.')
        historical_report(pd.DataFrame({'Symbol':pd.Series(dtype=str),'Coin':pd.Series(dtype=str),'Unlock UTC':pd.Series(dtype='datetime64[ns, UTC]'),'Date status':pd.Series(dtype=str),'Source':pd.Series(dtype=str)}),scope,search,selected_date)
        return
    d=pd.DataFrame(rows)
    d['Unlock UTC']=pd.to_datetime(d['Unlock UTC'],utc=True,errors='coerce')
    d['Days remaining']=(d['Unlock UTC']-pd.Timestamp.now(tz='UTC')).dt.total_seconds()/86400
    history=d[d['Unlock UTC']<pd.Timestamp.now(tz='UTC')].copy()
    if selected_date is not None:
        historical_report(d,scope,search,selected_date)
        return
    d=d[d['Days remaining'].between(0,min(horizon,60))]
    if scope=='Tracked coins':
        pairs=set(Path(__file__).with_name('pairs.txt').read_text().upper().split())|{'BTCUSDT','ETHUSDT','SOLUSDT','LINKUSDT','AAVEUSDT'}
        d=d[(d.Symbol.str.upper()+'USDT').isin(pairs)]
    d=d[d.Symbol.str.contains(search,case=False,regex=False)|d.Coin.fillna('').str.contains(search,case=False,regex=False)].sort_values('Unlock UTC')
    if horizon>60: st.warning('Selected window exceeds this source’s 60-day coverage.')
    st.metric('Matching provider events',len(d))
    st.caption('Ticker matches are provisional; confirm token identity and disputed dates before use.')
    selection=st.dataframe(d,hide_index=True,use_container_width=True,on_select='rerun',selection_mode='single-row',key='unlock_event_selection',column_config={'Source':st.column_config.LinkColumn('Source'),'Unlock USD':st.column_config.NumberColumn(format='dollar'),'Float impact %':st.column_config.NumberColumn(format='%.2f')})
    if d.empty: st.info('No matching events in this feed; not proof of no unlocks.')
    if selection.selection.rows:
        chosen=d.iloc[selection.selection.rows[0]]
        st.markdown("#### Selected coin research")
        st.write(chosen["Symbol"],chosen["Unlock UTC"],chosen["Date status"])
        st.caption("Confirm exact token identity before running ticker-based research. Historical patterns are descriptive, not unlock predictions.")
        if st.checkbox("I verified the token identity",key="unlock_identity_"+str(chosen.Symbol)):
            if st.button("Analyze historical unlock patterns"):
                past=history[(history.Symbol==chosen.Symbol)&(history["Date status"]=="Provider reported")].drop_duplicates("Unlock UTC").sort_values("Unlock UTC",ascending=False).head(10)
                studies=[]
                simulations=[]
                for event in past.itertuples(index=False,name=None):
                    row=dict(zip(past.columns,event))
                    try:
                        result,prices=event_study(str(chosen.Symbol).upper()+"USDT",row["Unlock UTC"])
                        simulations.extend({"Event":row["Unlock UTC"],**m} for m in entry_models(prices,row["Unlock UTC"]))
                        studies.append({"Event":row["Unlock UTC"],"Pattern":pattern(result)})
                    except Exception: studies.append({"Event":row["Unlock UTC"],"Pattern":"Data unavailable"})
                if studies: st.dataframe(pd.DataFrame(studies),hide_index=True)
                else: st.info("No historical events available for this token.")
                st.markdown("##### Entry model research")
                if simulations:
                    trades=pd.DataFrame(simulations)
                    ranking=trades.groupby(["Model","Direction","Entry offset h","Exit offset h"],as_index=False).agg(Events=("Net return %","size"),Mean_return=("Net return %","mean"),Median_return=("Net return %","median"),Win_rate=("Net return %",lambda x:100*(x>0).mean()))
                    ranking["Evidence"]="Exploratory — not validated"
                    st.dataframe(ranking.sort_values("Mean_return",ascending=False).round(3),hide_index=True)
                    with st.expander("Individual historical simulations"):
                        st.dataframe(trades,hide_index=True)
                        st.download_button("Export unlock model research",trades.to_csv(index=False),"unlock_model_research.csv")
                else: st.info("Insufficient completed historical windows for entry model comparison.")
                st.caption("Fixed time exits, 0.15% assumed cost per side; hourly spot closes are execution proxies. Shorts are hypothetical, without borrow, funding or liquidation. U07/U08 are timed recovery hypotheses, not confirmed reversals. No stop-loss optimization, out-of-sample validation or live orders. SMC disabled.")

    historical_report(history,scope,search)

@st.cache_data(ttl=300,show_spinner=False)
def historical_archive():
    r=requests.get("https://raw.githubusercontent.com/saicharanadepu/crypto/main/data/unlock_history.json",timeout=15)
    r.raise_for_status()
    return r.json()

def explain_impact(study,event,prices):
    import altair as alt
    def get(phase,h,col):
        x=study[(study.Phase==phase)&(study.Hours==h)][col]
        return None if x.empty or pd.isna(x.iloc[0]) else float(x.iloc[0])
    def fmt(x): return "Unavailable" if x is None else f"{x:+.2f}%"
    pre=get("Before",24,"Coin return %")
    available=[h for h in (4,12,24,48,72,168,720) if get("After",h,"Coin return %") is not None]
    h=max(available) if available else None
    post=get("After",h,"Coin return %") if h else None
    btc=get("After",h,"BTC return %") if h else None
    excess=get("After",h,"Excess return pp") if h else None
    a,b,c,d=st.columns(4)
    a.metric("24h before",fmt(pre));b.metric(f"{h}h after" if h else "After unlock",fmt(post));c.metric("BTC same window",fmt(btc));d.metric("Relative impact","Unavailable" if excess is None else f"{excess:+.2f} pp")
    lines=[f"{event.Symbol} unlock reference: {event['Unlock UTC']}. Schedule status: {event['Date status']}."]
    if pre is not None: lines.append(f"In the 24 hours before the event, the coin {'rose' if pre>=0 else 'fell'} by {abs(pre):.2f} percent.")
    if post is not None: lines.append(f"In the {h} hours after the event, the coin {'rose' if post>=0 else 'fell'} by {abs(post):.2f} percent.")
    if excess is not None: lines.append(f"It {'outperformed' if excess>=0 else 'underperformed'} Bitcoin by {abs(excess):.2f} percentage points over that same window. This is relative performance, not proof of unlock causation.")
    if 168 not in available: lines.append("The full seven-day post-event window is unavailable; this is a preliminary assessment.")
    for col in ("Unlock USD","Float impact %"):
        value=event.get(col)
        if value is not None and pd.notna(value): lines.append(f"Reported {col}: {value}.")
    lines.append("Actual token sales and causal price impact are not established by candle data. A single event cannot validate an entry model.")
    narrative=" ".join(lines)
    st.markdown("#### What happened and why it matters")
    st.write(narrative)
    st.download_button("Download explanation",narrative,"unlock_explanation.txt",key="unlock_explanation_download")
    st.markdown("#### Coin versus Bitcoin — event returns")
    chart=study.melt(id_vars=["Phase","Hours"],value_vars=["Coin return %","BTC return %"],var_name="Asset",value_name="Return").dropna(subset=["Return"])
    chart["Window"]=chart.Phase+" "+chart.Hours.astype(str)+"h"
    st.altair_chart(alt.Chart(chart).mark_bar().encode(x=alt.X("Window:N",sort=["Before 168h","Before 72h","Before 48h","Before 24h","After 24h","After 48h","After 72h","After 168h"]),xOffset="Asset:N",y="Return:Q",color="Asset:N",tooltip=["Window","Asset","Return"]),use_container_width=True)
    if not prices.empty:
        t=event["Unlock UTC"]
        p=prices[(prices.Time>=t-pd.Timedelta(days=7))&(prices.Time<=min(t+pd.Timedelta(days=7),pd.Timestamp.now(tz="UTC")))].copy()
        p["Hours"]=(p.Time-t).dt.total_seconds()/3600
        line=alt.Chart(p).mark_line().encode(x=alt.X("Hours:Q",title="Hours relative to unlock"),y=alt.Y("Close:Q",scale=alt.Scale(zero=False)),tooltip=["Time","Close","Volume"])
        rule=alt.Chart(pd.DataFrame({"Hours":[0]})).mark_rule(color="orange",strokeDash=[5,3]).encode(x="Hours:Q")
        st.altair_chart((line+rule).properties(title="Price action — orange line marks unlock reference"),use_container_width=True)
    patterns=[]
    for window in (4,12,24,48,72,168,720):
        for basis,col in (("Coin only","Coin return %"),("BTC relative","Excess return pp")):
            pre=get("Before",window,col); post=get("After",window,col)
            label="Incomplete" if pre is None or post is None else "Pre-rise / post-fall" if pre>0 and post<0 else "Pre-fall / recovery" if pre<0 and post>0 else "Persistent rise" if pre>0 and post>0 else "Persistent fall" if pre<0 and post<0 else "Flat / mixed"
            patterns.append({"Window hours":window,"Basis":basis,"Before":pre,"After":post,"Observed behavior":label})
    st.markdown("#### Pattern by research window")
    pattern_df=pd.DataFrame(patterns)
    counts=pattern_df[pattern_df.Basis=="Coin only"]["Observed behavior"].value_counts().rename_axis("Pattern").reset_index(name="Windows")
    left,right=st.columns(2)
    with left:
        st.altair_chart(alt.Chart(counts).mark_arc(innerRadius=45).encode(theta="Windows:Q",color="Pattern:N",tooltip=["Pattern","Windows"]).properties(title="Pattern distribution across windows"),use_container_width=True)
    with right:
        st.metric("Completed windows",int((pattern_df[pattern_df.Basis=="Coin only"]["Observed behavior"]!="Incomplete").sum()))
        st.caption("Overlapping windows are not independent trades.")
        st.dataframe(counts,hide_index=True)
    st.dataframe(pattern_df.round(3),hide_index=True)
    st.caption("Descriptive direction labels, not causal estimates. BTC-aligned entry backtests are not yet implemented.")
    return narrative

def historical_report(history,scope,search,selected_date=None):
    st.markdown("### Historical Unlock Event Analyzer")
    st.caption("UTC dates. Provider schedules are not proof of executed unlocks. Date-only records use midnight UTC as an analysis proxy.")
    day=selected_date if selected_date is not None else st.date_input("Unlock event date (UTC)",value=pd.Timestamp("2026-11-15").date(),max_value=pd.Timestamp.now(tz="UTC").date(),key="unlock_history_date")
    # Earlier research leads, not verified schedule records.
    leads={"2026-11-15":["STRK","SEI","SIGN","CYBER"],"2026-11-16":["CRO","ARB"],"2026-11-20":["ZRO"],"2026-11-23":["SOON"],"2026-11-24":["MON"],"2026-11-25":["XPL"],"2026-11-29":["FF"],"2026-11-30":["EIGEN","SUI"],"2026-12-01":["SUI"],"2026-12-02":["M","BTW","ENA"],"2026-12-03":["EVAA"],"2026-12-06":["HYPE","GRAM"]}
    records=history[history["Unlock UTC"].dt.date==day].copy()
    try:
        archive=historical_archive()
        saved=[]
        for e in archive.get("records",[]):
            t=pd.to_datetime(e.get("date"),utc=True,errors="coerce")
            if pd.isna(t) or t.date()!=day: continue
            saved.append({"Symbol":e["sym"],"Coin":e.get("name") or e["sym"],"Unlock UTC":t,"Date status":e["verification_status"],"Source":e["source_url"],"Execution status":e["execution_status"],"Token identity":e["slug"]})
        if saved:
            records=pd.concat([pd.DataFrame(saved),records],ignore_index=True).drop_duplicates(["Symbol","Unlock UTC"])
        st.caption("Archive refreshed: "+str(archive.get("timestamp"))+" | Stored schedule records: "+str(len(archive.get("records",[]))))
    except Exception:
        st.warning("Persistent archive unavailable; historical coverage is incomplete.")
    candidates=pd.DataFrame([{"Symbol":x,"Coin":x,"Unlock UTC":pd.Timestamp(day,tz="UTC"),"Date status":"Unverified research lead","Source":None} for x in leads.get(str(day),[])])
    if not candidates.empty:
        candidates=candidates[~candidates.Symbol.isin(records.Symbol)]
        records=pd.concat([records,candidates],ignore_index=True)
    if scope=="Tracked coins":
        pairs=set(Path(__file__).with_name("pairs.txt").read_text().upper().split())
        records=records[(records.Symbol.str.upper()+"USDT").isin(pairs)]
    records=records[records.Symbol.str.contains(search,case=False,regex=False)|records.Coin.fillna("").str.contains(search,case=False,regex=False)].reset_index(drop=True)
    st.metric("Matching event records / leads",len(records))
    if records.empty:
        st.info("No matching records for this date. Coverage is incomplete, not evidence of zero unlocks.")
        return
    st.dataframe(records[["Symbol","Unlock UTC","Date status","Source"]],hide_index=True)
    i=st.selectbox("Select unlock coin",list(records.index),format_func=lambda i:f"{records.loc[i,'Symbol']} | {records.loc[i,'Date status']}",key="unlock_history_coin")
    event=records.loc[i]
    if not st.checkbox("I checked token identity and event date; analyze as a research hypothesis",key="unlock_history_confirm_"+str(day)+str(event.Symbol)): return
    with st.expander("Token supply, fundamentals and research paper",expanded=True):
        supply_report(event)
    try:
        study,prices=event_study(str(event.Symbol).upper()+"USDT",event["Unlock UTC"])
        explain_impact(study,event,prices)
        st.caption("Seven-day pattern: "+pattern(study))
        with st.expander("Detailed return calculations"):
            st.dataframe(study.round(3),hide_index=True)
        if not prices.empty:
            t=event["Unlock UTC"]
            p=prices[(prices.Time>=t-pd.Timedelta(days=7))&(prices.Time<=min(t+pd.Timedelta(days=7),pd.Timestamp.now(tz="UTC")))].copy()
            p["Hours from unlock"]=(p.Time-t).dt.total_seconds()/3600
            st.bar_chart(p.set_index("Hours from unlock")["Volume"])
            st.caption("Hourly quote volume (USDT), not directional buying/selling volume. Hour 0 is the event reference.")
            models=pd.DataFrame(entry_models(prices,t))
            if not models.empty: st.dataframe(models.round(4),hide_index=True)
            st.download_button("Export hourly event records",p.to_csv(index=False),"unlock_event_hourly.csv",key="unlock_history_export")
        st.download_button("Export event impact report",study.to_csv(index=False),"unlock_event_report.csv",key="unlock_impact_export")
        st.caption("Incomplete future windows remain blank. Single-event simulations are exploratory, not strategy validation.")
        with st.expander("Independent SMC model experiment — all 18 models"):
            st.caption("Hourly closed candles, event ±7 days, next-open paper entry, fixed 2R, stop-first on ambiguous bars. Separate from pure unlock research.")
            if st.button("Run SMC historical experiment",key="unlock_smc_run"):
                try:
                    smc_event_report(prices,event["Unlock UTC"])
                except Exception as exc: st.warning("SMC experiment unavailable: "+str(exc))
    except Exception as e: st.warning("Historical candle data unavailable: "+str(e))

def smc_event_report(prices,event):
    from btc_reversal import MODELS,detect
    import altair as alt
    d=prices[prices.Time<=pd.Timestamp.now(tz="UTC")].sort_values("timestamp").reset_index(drop=True)
    t=int(pd.Timestamp(event).timestamp())
    rows=[]
    active={}
    for i in range(99,len(d)):
        bar=d.iloc[i]; stamp=int(bar.timestamp)
        if stamp<t-7*86400 or stamp>=t+7*86400: continue
        for key,trade in list(active.items()):
            sign=key[1]
            if trade["Entry"] is None:
                e=float(bar.open)*(1+sign*.0005)
                if sign*(e-trade["Stop"])<=0:
                    del active[key];continue
                trade["Entry"]=e;trade["Risk"]=abs(e-trade["Stop"]);trade["Target"]=e+sign*2*trade["Risk"]
            e=trade["Entry"]; stop=trade["Stop"]; target=trade["Target"]
            hit_stop=bar.low<=stop if sign==1 else bar.high>=stop
            hit_target=bar.high>=target if sign==1 else bar.low<=target
            if hit_stop or hit_target:
                x=(min(stop,bar.open) if sign==1 else max(stop,bar.open)) if hit_stop else target
                x*=1-sign*.0005
                rows.append({**trade,"Outcome":"SL" if hit_stop else "TP2","Net R":(sign*(x-e)-.001*(e+x))/trade["Risk"]})
                del active[key]
        window=d.iloc[max(0,i-499):i+1].reset_index(drop=True)
        for model in MODELS:
            for side in (1,-1):
                key=(model,side)
                if key in active: continue
                out=detect(window,side,model)
                if "Reference entry" not in out: continue
                signal=pd.to_datetime(out.get("Signal UTC"),utc=True,errors="coerce")
                if pd.isna(signal) or int(signal.timestamp())!=stamp: continue
                active[key]={"Model":model,"Side":"BUY" if side==1 else "SHORT","Entry":None,"Stop":float(out["Stop"]),"Signal":signal}
    st.metric("Unresolved setups",len(active))
    if not rows:
        st.info("No resolved trades in this event window.");return
    trades=pd.DataFrame(rows)
    rank=trades.groupby(["Model","Side"],as_index=False).agg(Closed=("Net R","size"),Net_R=("Net R","sum"),Expectancy=("Net R","mean"),Win_rate=("Outcome",lambda x:100*(x=="TP2").mean()))
    st.dataframe(rank.sort_values("Net_R",ascending=False).round(3),hide_index=True)
    counts=trades.Outcome.value_counts().rename_axis("Outcome").reset_index(name="Trades")
    st.altair_chart(alt.Chart(counts).mark_arc(innerRadius=45).encode(theta="Trades:Q",color="Outcome:N",tooltip=["Outcome","Trades"]),use_container_width=True)
    st.caption("Single-event exploratory results; unresolved trades excluded from rankings. No funding or liquidation. Not a validated best strategy.")

@st.cache_data(ttl=3600,show_spinner=False)
def cg_lookup(query):
    r=requests.get("https://api.coingecko.com/api/v3/search",params={"query":query},timeout=15);r.raise_for_status()
    return r.json().get("coins",[])
@st.cache_data(ttl=3600,show_spinner=False)
def cg_profile(coin_id):
    r=requests.get("https://api.coingecko.com/api/v3/coins/"+coin_id,params={"localization":"false","tickers":"false","community_data":"false","developer_data":"false"},timeout=20);r.raise_for_status()
    return r.json()
def supply_report(event):
    import altair as alt
    import re
    from html import unescape
    try:
        candidates=[c for c in cg_lookup(str(event.Symbol)) if str(c.get("symbol","")).upper()==str(event.Symbol).upper()]
        if not candidates:
            st.info("No matching CoinGecko identity.");return
        ids={c["id"]:c["name"] for c in candidates}
        cid=st.selectbox("Confirm fundamental data identity",[""]+list(ids),format_func=lambda x:ids.get(x,"Select exact project"),key="unlock_cg_identity_"+str(event.Symbol))
        if not cid:return
        p=cg_profile(cid);m=p.get("market_data",{})
        def fmt(x):return "Unavailable" if x is None else f"{x:,.2f}"
        c,t,mx=[m.get(k) for k in ("circulating_supply","total_supply","max_supply")]
        a,b,d=st.columns(3)
        a.metric("Circulating tokens",fmt(c));b.metric("Total minted net of burns",fmt(t));d.metric("Maximum supply",fmt(mx))
        if c is not None and t and 0<=c<=t:
            data=pd.DataFrame({"Supply":["Circulating","Non-circulating minted"],"Tokens":[c,t-c]})
            st.altair_chart(alt.Chart(data).mark_arc(innerRadius=55).encode(theta="Tokens:Q",color="Supply:N",tooltip=["Supply","Tokens"]).properties(title="Current minted supply distribution"),use_container_width=True)
            st.metric("Circulating share of minted supply",f"{100*c/t:.2f}%")
        if mx and c is not None and 0<=c<=mx:st.metric("Circulating share of maximum supply",f"{100*c/mx:.2f}%")
        st.caption("Current supply snapshot, not historical event-date supply. Non-circulating and unminted tokens are not necessarily locked.")
        st.write("Verified cumulative unlocked percentage and remaining locked tokens: unavailable without vesting evidence.")
        for k in ("Unlock USD","Float impact %"):
            v=event.get(k)
            if v is not None and pd.notna(v):st.write(f"Reported event {k}: {v}")
        cap=m.get("market_cap",{}).get("usd");fdv=m.get("fully_diluted_valuation",{}).get("usd")
        a,b=st.columns(2);a.metric("Market cap USD",fmt(cap));b.metric("FDV USD",fmt(fdv))
        desc=unescape(re.sub(r"<[^>]+>","",p.get("description",{}).get("en") or "No description available."))
        links=p.get("links",{});paper=links.get("whitepaper");home=next((x for x in links.get("homepage",[]) if x),"")
        st.markdown("#### Project fundamentals")
        st.write(desc[:3500])
        st.write("Categories: "+", ".join(p.get("categories") or []))
        if home:st.write("Project website: "+home)
        if paper:st.write("Whitepaper: "+paper)
        st.markdown("#### Potential and risks — research checklist")
        st.write("Assess real usage, token demand and value capture, adoption, competition, security, vesting beneficiaries and dilution. Project descriptions alone do not establish investment potential.")
        st.caption("Source: CoinGecko /coins/"+cid+" | Updated: "+str(p.get("last_updated")))
        vesting_research(cid,event,p)
    except Exception as e:st.warning("Fundamental data unavailable: "+str(e))

@st.cache_data(ttl=3600,show_spinner=False)
def llama_emissions():
    import os
    key=os.getenv("DEFILLAMA_API_KEY")
    if not key:
        try: key=st.secrets.get("DEFILLAMA_API_KEY")
        except Exception: pass
    if not key: return None
    r=requests.get("https://pro-api.llama.fi/api/emissions",headers={"x-api-key":key},timeout=20)
    if r.status_code!=200: raise ValueError("Vesting provider HTTP "+str(r.status_code))
    data=r.json()
    if not isinstance(data,list): raise ValueError("Unexpected vesting schema")
    return data

def vesting_research(cid,event,profile):
    import altair as alt
    st.markdown("#### Vesting evidence and future releases")
    st.link_button("Explore DefiLlama vesting research","https://defillama.com/unlocks")
    try:
        data=llama_emissions()
        matches=[x for x in (data or []) if x.get("gecko_id")==cid]
        if len(matches)==1:
            x=matches[0]
            locked=x.get("totalLocked"); maximum=x.get("maxSupply")
            if isinstance(locked,(int,float)) and isinstance(maximum,(int,float)) and maximum>0 and 0<=locked<=maximum:
                share=100*locked/maximum
                a,b=st.columns(2)
                a.metric("Provider locked share of maximum",f"{share:.2f}%")
                b.metric("Provider locked tokens",f"{locked:,.0f}")
                st.caption("Provider schedule estimate; complement includes any unscheduled supply and is not independently verified unlocked supply.")
            st.write("Provider next event",x.get("nextEvent"))
            with st.expander("Provider event records and sources"):
                st.json({"events":x.get("events"),"sources":x.get("sources"),"unlocksPerDay":x.get("unlocksPerDay")})
        else: st.info("Exact vesting record unavailable. Optional DefiLlama Pro API key required for this integration.")
    except Exception as exc: st.warning("Vesting provider unavailable: "+str(exc))
    try:
        records=historical_archive().get("records",[])
        slug=event.get("Token identity")
        if not isinstance(slug,str) or not slug:
            st.info("No confirmed archive identity; future schedule not joined by ticker alone.")
        else:
            future=[]
            for x in records:
                if x.get("slug")!=slug: continue
                t=pd.to_datetime(x.get("date"),utc=True,errors="coerce")
                if pd.isna(t) or t<=pd.Timestamp.now(tz="UTC"):continue
                future.append({"Date UTC":t,"Reported USD":x.get("usd"),"Verification":x.get("verification_status"),"Source":x.get("source_url")})
            if future:
                frame=pd.DataFrame(future).sort_values("Date UTC")
                st.metric("Known future schedule records",len(frame))
                st.dataframe(frame,hide_index=True)
                st.caption("Known records only; not a complete lifetime vesting schedule.")
            else: st.info("No future records in archive; remaining vesting is unknown.")
    except Exception: st.info("Schedule archive unavailable.")
    st.markdown("#### Independent fundamental research evidence")
    st.caption("Enter independently reviewed findings with source URLs. Missing dimensions remain unscored. This is a reviewer rubric, not an automated whitepaper analysis or investment prediction.")
    dimensions={"Technology and security":20,"Token utility and value capture":20,"Adoption and usage":20,"Revenue and sustainability":15,"Competition and execution":10,"Vesting and dilution":15}
    total=0; covered=0; findings=[]
    for i,(label,weight) in enumerate(dimensions.items()):
        with st.expander(label):
            rating=st.selectbox("Evidence assessment",["Not reviewed","Weak","Mixed","Strong"],key=f"fund_rating_{cid}_{i}")
            source=st.text_input("Evidence URL",key=f"fund_source_{cid}_{i}")
            note=st.text_area("Independent finding",key=f"fund_note_{cid}_{i}")
            if rating!="Not reviewed" and source.startswith("https://") and note.strip():
                covered+=weight; total+=weight*{"Weak":0,"Mixed":.5,"Strong":1}[rating]
                findings.append({"Dimension":label,"Assessment":rating,"Weight":weight,"Source":source,"Finding":note})
    st.metric("Reviewed evidence coverage",f"{covered}%")
    if covered==100: st.metric("Reviewer fundamental score",f"{total:.1f}/100")
    else: st.info("Overall score withheld until all evidence dimensions are reviewed.")
    if findings:
        st.download_button("Export fundamental research evidence",pd.DataFrame(findings).to_csv(index=False),file_name=cid+"_fundamental_research.csv",key="fund_export_"+cid)
