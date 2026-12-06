import pandas as pd
import streamlit as st
import requests
import io
import os
COLS=['Asset','Unlock UTC','Tokens','Circulating supply','Price USD','Daily volume USD','Recipient','Source URL']
@st.cache_data(ttl=900)
def quotes():
    r=requests.get('https://api.coingecko.com/api/v3/coins/markets',params={'vs_currency':'usd','per_page':250,'page':1},timeout=15)
    r.raise_for_status()
    return pd.DataFrame(r.json())
@st.cache_data(ttl=3600,show_spinner=False)
def live_schedule(key):
    try:
        r=requests.get('https://pro-api.llama.fi/'+key+'/api/emissions',timeout=25)
        if r.status_code!=200: raise ValueError('Provider HTTP '+str(r.status_code))
        data=r.json()
        if not isinstance(data,list): raise ValueError('Unexpected schedule response')
        return data
    except requests.RequestException: raise ValueError('Unlock provider connection failed') from None

@st.cache_data(ttl=300,show_spinner=False)
def free_snapshot():
    r=requests.get('https://raw.githubusercontent.com/saicharanadepu/crypto/main/data/unlocks.json',timeout=15)
    r.raise_for_status()
    return r.json()

def free_calendar(horizon,scope,search):
    st.markdown('#### Free hybrid unlock intelligence')
    if st.button('Refresh saved unlock data'): free_snapshot.clear()
    try: data=free_snapshot()
    except Exception:
        from pathlib import Path
        import json
        cfg=json.loads(Path(__file__).with_name('unlock_sources.json').read_text())
        data={'timestamp':None,'events':[], 'diagnostics':[{'Source':'Background snapshot','Status':'Not available; no successful snapshot retrieved'}], 'configured_feeds':len(cfg['official_feeds']),'configured_contracts':len(cfg['vesting_contracts'])}
        st.warning('No saved unlock snapshot. Source coverage is unverified.')
        st.markdown('[Open background workflow](https://github.com/saicharanadepu/crypto/actions/workflows/unlock-scan.yml)')
    from pathlib import Path
    pairs=set(Path(__file__).with_name('pairs.txt').read_text().upper().split())|{'BTCUSDT','ETHUSDT','SOLUSDT','LINKUSDT','AAVEUSDT'}
    rows=pd.DataFrame(data.get('events',[]))
    covered=set(rows['Pair']) & pairs if not rows.empty else set()
    a,b,c=st.columns(3)
    a.metric('Tracked pairs',len(pairs));b.metric('Pairs with sourced events',len(covered));c.metric('Unverified coverage',len(pairs-covered))
    st.caption('Last saved scan: '+str(data.get('timestamp') or 'Not available')+' | Sourced events are not proof of complete schedules.')
    if data.get('timestamp') and pd.Timestamp.now(tz='UTC')-pd.Timestamp(data['timestamp'])>pd.Timedelta(hours=26): st.warning('Snapshot is stale.')
    from unlock_impact import calendar_rows
    st.markdown('##### Unlock Impact — research watchlist')
    impact=pd.DataFrame(calendar_rows(data.get('events',[]),pd.Timestamp.now(tz='UTC'),horizon))
    if not impact.empty:
        if scope=='Tracked coins': impact=impact[impact['Pair'].isin(pairs)]
        impact=impact[impact['Pair'].str.contains(search,case=False,regex=False)]
        st.dataframe(impact,hide_index=True)
    else: st.info('No sourced events in the selected window; historical coverage unknown.')
    st.caption('Past scheduled dates are not proof of execution. Historical price measurements and confirmed trade setups are not yet connected.')
    if not rows.empty:
        rows['Unlock UTC']=pd.to_datetime(rows['Unlock UTC'],utc=True,errors='coerce')
        rows['Days remaining']=(rows['Unlock UTC']-pd.Timestamp.now(tz='UTC')).dt.total_seconds()/86400
        rows=rows[rows['Days remaining'].between(0,horizon)]
        if scope=='Tracked coins': rows=rows[rows['Pair'].isin(pairs)]
        rows=rows[rows['Pair'].str.contains(search,case=False,regex=False)]
        st.metric('Upcoming sourced events',len(rows))
        if rows.empty: st.info('No sourced events match this window; coverage may be incomplete.')
        st.dataframe(rows.sort_values('Unlock UTC'),hide_index=True,column_config={'Source URL':st.column_config.LinkColumn('Source')})
        st.download_button('Export free calendar',rows.to_csv(index=False),'free_unlocks.csv')
    else: st.warning('No sourced events configured or retrieved. Upcoming unlock risk is unknown.')
    st.markdown('##### Public schedule research')
    st.caption('Open provider pages directly; these are research links, not an automated data feed.')
    st.markdown('[All provider schedules](https://defillama.com/unlocks) · [Tokenomist](https://tokenomist.ai/)')
    with st.expander('Coverage and source diagnostics'):
        st.write('Configured feeds:',data.get('configured_feeds',0),'Configured contracts:',data.get('configured_contracts',0))
        st.dataframe(pd.DataFrame(data.get('diagnostics',[])),hide_index=True)
        st.dataframe(pd.DataFrame({'Pair':sorted(pairs),'Coverage':['Sourced event; partial coverage' if p in covered else 'Unverified' for p in sorted(pairs)]}),hide_index=True)
        st.write('On-chain observations (not inferred unlock dates)')
        st.dataframe(pd.DataFrame(data.get('observations',[])),hide_index=True)
    st.caption('Supply-pressure bands are heuristic, not price forecasts. Unknown dates and amounts remain unknown.')

def render():
    st.subheader('Token Unlock Intelligence')
    st.caption('Dynamic countdowns and supply-risk calculations from sourced schedules. No automatic sell signal.')
    horizon=st.radio('Upcoming unlocks — days',[7,15,30,60,90,180,365],index=2,horizontal=True,key='global_unlock_horizon')
    scope=st.radio('Coin universe',['All available coins','Tracked coins'],horizontal=True,key='unlock_scope')
    search=st.text_input('Search coin or ticker',key='global_unlock_search')
    from unlock_pulse import render as render_pulse
    render_pulse(horizon,scope,search)
    free_calendar(horizon,scope,search)
    st.markdown('#### Optional premium provider calendar')
    key=os.getenv('DEFILLAMA_API_KEY')
    if not key:
        try: key=st.secrets.get('DEFILLAMA_API_KEY')
        except Exception: key=None
    if key:
        try:
            records=live_schedule(key)
            rows=[{'Asset':x.get('name'),'Token':x.get('token'),'CoinGecko ID':x.get('gecko_id'),'Circulating supply':x.get('circSupply'),'Locked supply':x.get('totalLocked'),'Next event':x.get('nextEvent'),'Unlocks per day':x.get('unlocksPerDay')} for x in records]
            live=pd.DataFrame(rows)
            q=search
            if not live.empty:
                live=live[live.Asset.fillna('').astype(str).str.contains(q,case=False,regex=False)|live.Token.fillna('').astype(str).str.contains(q,case=False,regex=False)]
                def event_date(x):
                    if isinstance(x,dict): x=x.get('timestamp',x.get('date'))
                    if isinstance(x,(int,float)) and not isinstance(x,bool):
                        return pd.to_datetime(x,unit='ms' if x>1e12 else 's',utc=True,errors='coerce')
                    if isinstance(x,str): return pd.to_datetime(x,utc=True,errors='coerce')
                    return pd.NaT
                live['Unlock UTC']=pd.to_datetime(live['Next event'].map(event_date),utc=True,errors='coerce')
                live['Days remaining']=(live['Unlock UTC']-pd.Timestamp.now(tz='UTC')).dt.total_seconds()/86400
                unknown=int(live['Unlock UTC'].isna().sum())
                st.caption(f'{unknown} records without parseable dates excluded; provider next-event coverage only.')
                live=live[live['Days remaining'].between(0,horizon)].sort_values('Unlock UTC')
                if scope=='Tracked coins':
                    from pathlib import Path
                    pairs=set(Path(__file__).with_name('pairs.txt').read_text().upper().split())|{'BTCUSDT','ETHUSDT','SOLUSDT','LINKUSDT','AAVEUSDT'}
                    live=live[(live.Token.fillna('').astype(str).str.upper()+'USDT').isin(pairs)]
                live=live.drop(columns=['Next event'])
            st.metric('Provider records matching search',len(live))
            st.dataframe(live,hide_index=True,use_container_width=True)
            st.caption('DefiLlama API data cached for one hour. Next-event fields are shown as supplied; no inferred unlock dates.')
        except Exception: st.warning('Live unlock feed unavailable. Check API subscription and secret configuration.')
    else:
        st.info('Premium DefiLlama feed disabled. Free calendar above does not require a subscription.')
    st.markdown('#### Sourced schedule fallback')
    template=pd.DataFrame(columns=COLS+['CoinGecko ID'])
    st.download_button('Download schedule template',template.to_csv(index=False),'unlock_template.csv')
    upload=st.file_uploader('Import sourced unlock schedule CSV',type=['csv'],key='unlock_csv')
    if upload:
        try:
            raw=pd.read_csv(io.BytesIO(upload.getvalue()))
            if not set(COLS).issubset(raw.columns): raise ValueError('Missing required template columns')
        except Exception as e:
            st.error(str(e));return
    else: raw=template
    raw=st.data_editor(raw,num_rows='dynamic',key='unlock_editor_'+str(upload.file_id if upload else 'manual'))
    if raw.empty:
        st.warning('No schedule data loaded; coverage is unknown, not zero unlocks.');return
    d=raw.copy()
    for c in ['Tokens','Circulating supply','Price USD','Daily volume USD']:
        d[c]=pd.to_numeric(d[c],errors='coerce')
        d.loc[d[c]<=0,c]=float('nan')
    if st.checkbox('Use live USD quotes and volume by exact CoinGecko ID'):
        try:
            if st.button('Refresh live quotes'): quotes.clear()
            q=quotes().set_index('id')
            ids=d.get('CoinGecko ID',pd.Series('',index=d.index))
            d['Price USD']=ids.map(q.current_price)
            d['Daily volume USD']=ids.map(q.total_volume)
            st.caption('Live quotes cached up to 15 minutes; top 250 market-cap assets only. Unmatched IDs remain blank.')
        except Exception:
            d[['Price USD','Daily volume USD']]=float('nan')
            st.warning('Live quotes unavailable; USD calculations withheld.')
    d['Unlock UTC']=pd.to_datetime(d['Unlock UTC'],utc=True,errors='coerce')
    now=pd.Timestamp.now(tz='UTC')
    d['Days remaining']=(d['Unlock UTC']-now).dt.total_seconds()/86400
    d['Float impact %']=100*d.Tokens/d['Circulating supply']
    d['Unlock USD']=d.Tokens*d['Price USD']
    d['Value / daily volume']=d['Unlock USD']/d['Daily volume USD']
    d['Supply pressure']=pd.cut(d['Float impact %'],[-float('inf'),1,3,5,float('inf')],right=False,labels=['Low','Moderate','High','Very high']).astype('string').fillna('Unknown')
    valid=d['Source URL'].fillna('').astype(str).str.match(r'^https?://') & d.Asset.fillna('').astype(str).str.strip().ne('') & d['Unlock UTC'].notna() & d.Tokens.notna()
    st.caption(f'{int((~valid).sum())} incomplete rows excluded. Source links are user-supplied, not independently verified.')
    d=d[valid].drop_duplicates(subset=['Asset','Unlock UTC','Tokens','Recipient','Source URL'])
    d=d[d['Days remaining'].between(0,horizon)].sort_values('Unlock UTC')
    d=d[d.Asset.astype(str).str.contains(search,case=False,regex=False)]
    a,b,c=st.columns(3)
    a.metric('Scheduled rows',len(d))
    b.metric('Known unlock value',f'${d["Unlock USD"].sum():,.0f}' if d['Unlock USD'].notna().any() else 'Unknown')
    c.metric('High / very high pressure',int(d['Supply pressure'].isin(['High','Very high']).sum()))
    st.caption(f'USD coverage: {d["Unlock USD"].notna().sum()}/{len(d)} rows. Float denominator is supplied reference circulating supply, not a forecast.')
    if not d.empty:
        chart=d.dropna(subset=['Unlock USD']).groupby(d['Unlock UTC'].dt.date)['Unlock USD'].sum()
        if not chart.empty: st.bar_chart(chart)
    st.dataframe(d,hide_index=True,column_config={'Source URL':st.column_config.LinkColumn('Source'),'Days remaining':st.column_config.NumberColumn(format='%.1f'),'Float impact %':st.column_config.NumberColumn(format='%.2f'),'Unlock USD':st.column_config.NumberColumn(format='dollar')})
    st.download_button('Export filtered unlock calendar',d.to_csv(index=False),'unlock_calendar.csv')
    st.caption('Unlocks do not equal immediate sales. Thresholds are heuristic; recipient, liquidity and market structure need separate review. Refresh page to update countdowns; session edits are not durable.')
