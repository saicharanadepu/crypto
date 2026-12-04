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
    d=d[d['Days remaining'].between(0,min(horizon,60))]
    if scope=='Tracked coins':
        pairs=set(Path(__file__).with_name('pairs.txt').read_text().upper().split())|{'BTCUSDT','ETHUSDT','SOLUSDT','LINKUSDT','AAVEUSDT'}
        d=d[(d.Symbol.str.upper()+'USDT').isin(pairs)]
    d=d[d.Symbol.str.contains(search,case=False,regex=False)|d.Coin.fillna('').str.contains(search,case=False,regex=False)].sort_values('Unlock UTC')
    if horizon>60: st.warning('Selected window exceeds this source’s 60-day coverage.')
    st.metric('Matching provider events',len(d))
    st.caption('Ticker matches are provisional; confirm token identity and disputed dates before use.')
    st.dataframe(d,hide_index=True,use_container_width=True,column_config={'Source':st.column_config.LinkColumn('Source'),'Unlock USD':st.column_config.NumberColumn(format='dollar'),'Float impact %':st.column_config.NumberColumn(format='%.2f')})
    if d.empty: st.info('No matching events in this feed; not proof of no unlocks.')
