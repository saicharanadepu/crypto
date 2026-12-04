import pandas as pd
import streamlit as st
import requests
import io
COLS=['Asset','Unlock UTC','Tokens','Circulating supply','Price USD','Daily volume USD','Recipient','Source URL']
@st.cache_data(ttl=900)
def quotes():
    r=requests.get('https://api.coingecko.com/api/v3/coins/markets',params={'vs_currency':'usd','per_page':250,'page':1},timeout=15)
    r.raise_for_status()
    return pd.DataFrame(r.json())
def render():
    st.subheader('Token Unlock Intelligence')
    st.caption('Dynamic countdowns and supply-risk calculations from sourced schedules. No automatic sell signal.')
    st.link_button('Browse live DefiLlama unlock calendar','https://defillama.com/unlocks')
    st.info('Automated schedule API requires a supported data feed. Free mode accepts sourced CSV schedules and optional live CoinGecko quotes.')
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
    horizon=st.radio('Upcoming window (days)',[7,30,90,365],index=1,horizontal=True)
    d=d[d['Days remaining'].between(0,horizon)].sort_values('Unlock UTC')
    search=st.text_input('Search unlock asset')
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
