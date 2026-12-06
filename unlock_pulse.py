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
    start=int((t-pd.Timedelta(days=8)).timestamp()*1000)
    end=int(min(t+pd.Timedelta(days=8),pd.Timestamp.now(tz="UTC")).timestamp()*1000)
    if end<=start: return pd.DataFrame()
    r=requests.get("https://api.binance.com/api/v3/klines",params={"symbol":symbol,"interval":"1h","startTime":start,"endTime":end,"limit":1000},timeout=15)
    r.raise_for_status()
    raw=r.json()
    if not isinstance(raw,list): raise ValueError("Invalid candle response")
    if not raw: return pd.DataFrame()
    d=pd.DataFrame(raw)
    return pd.DataFrame({"Time":pd.to_datetime(d[6],unit="ms",utc=True),"Close":pd.to_numeric(d[4]),"Volume":pd.to_numeric(d[7])})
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
    for h in (24,48,72,168):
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

@st.cache_data(ttl=300,show_spinner=False)
def technical(symbol):
    from btc_reversal import detect
    from smc_strategy_registry import STRATEGIES
    r=requests.get("https://api.binance.com/api/v3/klines",params={"symbol":symbol,"interval":"15m","limit":500},timeout=15)
    r.raise_for_status()
    raw=pd.DataFrame(r.json())
    d=pd.DataFrame({"timestamp":pd.to_numeric(raw[0])//1000,"open":pd.to_numeric(raw[1]),"high":pd.to_numeric(raw[2]),"low":pd.to_numeric(raw[3]),"close":pd.to_numeric(raw[4]),"volume":pd.to_numeric(raw[5])})
    d=d[pd.to_numeric(raw[6])<pd.Timestamp.now(tz="UTC").timestamp()*1000].reset_index(drop=True)
    results=[]
    for model in (STRATEGIES['SMC01'][0],):
        for side in (1,-1):
            out=detect(d,side,model)
            if "Reference entry" in out:
                results.append({"Strategy":"SMC01 · Strict",**out})
    return results

def render(horizon,scope,search):
    st.markdown('#### Unlock Pulse — public calendar')
    st.caption('Source: [Unlock Pulse](https://billibo6.github.io/unlockpulse/) · third-party schedules, not independently verified · maximum 60-day coverage.')
    if st.button('Refresh Unlock Pulse'): fetch.clear()
    try:
        data=fetch()
        st.session_state['pulse_last_good']=data
    except Exception:
        data=st.session_state.get('pulse_last_good')
        if data is None:
            st.warning('Unlock Pulse unavailable; no cached data.');return
        st.warning('Showing last retrieved session data; may be stale.')
    rows=[]
    for e in data['events']:
        if not isinstance(e,dict) or not e.get('sym') or not e.get('date'): continue
        docs=(e.get('verify') or {}).get('docs') or {}
        b=pd.to_numeric(e.get('B'),errors='coerce')
        rows.append({'Coin':e.get('name'),'Symbol':e['sym'],'Unlock UTC':e['date'],'Unlock USD':e.get('usd'),'Float impact %':b*100 if pd.notna(b) else None,'Strength':e.get('strength'),'Type':e.get('type'),'Recipients':str(e.get('alloc') or ''),'Date status':'Unconfirmed' if e.get('date_unconfirmed') else 'Disputed' if docs.get('match') in ('date_differs','amount_differs') else 'Provider reported','Document date':docs.get('doc_date'),'Document share of total %':docs.get('doc_pct_total'),'Source':'https://billibo6.github.io/unlockpulse/unlock/'+str(e.get('slug',''))+'.html'})
    if not rows: st.warning('Feed contains no usable events; coverage unknown.');return
    d=pd.DataFrame(rows)
    d['Unlock UTC']=pd.to_datetime(d['Unlock UTC'],utc=True,errors='coerce')
    d['Days remaining']=(d['Unlock UTC']-pd.Timestamp.now(tz='UTC')).dt.total_seconds()/86400
    history=d[d['Unlock UTC']<pd.Timestamp.now(tz='UTC')].copy()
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
        st.caption("Confirm exact token identity before running ticker-based research. Signals are technical observations, not unlock predictions.")
        if st.checkbox("I verified the token identity",key="unlock_identity_"+str(chosen.Symbol)):
            if st.button("Analyze historical patterns and strict SMC01"):
                past=history[(history.Symbol==chosen.Symbol)&(history["Date status"]=="Provider reported")].drop_duplicates("Unlock UTC").sort_values("Unlock UTC",ascending=False).head(10)
                studies=[]
                for event in past.itertuples(index=False,name=None):
                    row=dict(zip(past.columns,event))
                    try:
                        result,_=event_study(str(chosen.Symbol).upper()+"USDT",row["Unlock UTC"])
                        studies.append({"Event":row["Unlock UTC"],"Pattern":pattern(result)})
                    except Exception: studies.append({"Event":row["Unlock UTC"],"Pattern":"Data unavailable"})
                if studies: st.dataframe(pd.DataFrame(studies),hide_index=True)
                else: st.info("No historical events available for this token.")
                try:
                    signals=technical(str(chosen.Symbol).upper()+"USDT")
                    if signals: st.dataframe(pd.DataFrame(signals),hide_index=True)
                    else: st.info("No confirmed 15-minute strict SMC01 reference signals.")
                except Exception as e: st.warning("Technical data unavailable: "+type(e).__name__)
                st.caption("Research only. No paper execution or validated unlock strategy ranking yet.")

    with st.expander("Historical unlock impact research",expanded=True):
        st.caption("Provider-reported historical events only. Ticker identity and event date must be confirmed before interpreting results.")
        if scope=="Tracked coins":
            history=history[(history.Symbol.str.upper()+"USDT").isin(pairs)]
        history=history[history.Symbol.str.contains(search,case=False,regex=False)|history.Coin.fillna("").str.contains(search,case=False,regex=False)].sort_values("Unlock UTC",ascending=False)
        if history.empty:
            st.info("This feed returned no matching historical events. Historical impact cannot be established.")
        else:
            history=history.reset_index(drop=True)
            i=st.selectbox("Historical event",list(history.index),format_func=lambda i:f"{history.loc[i,'Symbol']} · {history.loc[i,'Unlock UTC']} · {history.loc[i,'Date status']}")
            event=history.loc[i]
            if st.button("Analyze historical price impact"):
                try:
                    study,prices=event_study(str(event.Symbol).upper()+"USDT",event["Unlock UTC"])
                    st.dataframe(study.round(3),hide_index=True,use_container_width=True)
                    if not prices.empty: st.line_chart(prices.set_index("Time")["Close"])
                    st.caption("Descriptive event returns, not causal effects or trade backtests. Missing or future windows remain blank.")
                except Exception as e: st.warning("Historical candle data unavailable: "+type(e).__name__)
