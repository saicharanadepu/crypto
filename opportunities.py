import pandas as pd
import streamlit as st
import requests

def extra(d,h):
    c=d.iloc[-1]; p=d.iloc[-21:-1]; x=h.iloc[-1]; q=h.iloc[-21:-1]
    rv=x.volume/q.volume.mean() if q.volume.mean()>0 else 0
    top=bool(c.high>p.high.max() and c.close<p.high.max())
    weak=bool(x.close<q.low.min())
    early=bool(x.close>q.high.max() and rv>=1.5 and c.close>p.close.mean())
    return {'Daily upper sweep':top,'4H support failure':weak,'Early momentum breakout':early}

def table(v,cols,key):
    st.metric('Matching assets',len(v))
    if v.empty: st.info('No matching verified candle conditions in this scan.')
    cols=[c for c in cols if c in v]
    st.dataframe(v[cols],hide_index=True,use_container_width=True)
    st.download_button('Export section',v[cols].to_csv(index=False),key+'.csv',key=key)

def opportunities(df):
    st.caption('Closed-candle technical research only. No automatic orders or verified investment recommendations.')
    if '1D Setup' not in df:
        st.info('Run the market scanner first.');return
    v=df[df['1D Setup'].notna()].copy()
    tabs=st.tabs(['Buy Opportunities','Early Rally Detection','Profit Booking Zones','Potential Market Tops'])
    base=['Pair','Data source','4H close','Daily close']
    with tabs[0]:
        st.subheader('Technical buy opportunities')
        st.caption('Daily and 4H candidates aligned; fundamentals and unlocks must still be verified.')
        table(v[v.Alignment.eq('Both technical candidates')],base+['1D Buy low','1D Buy high','1D Invalidation','1D Next TP','1D RR at close','4H RR at close','1D Evidence','4H Evidence'],'buy_opportunities')
    with tabs[1]:
        st.subheader('Early rally detection')
        mask=v.Signal.eq('RALLY WATCH') | v.get('Early momentum breakout',pd.Series(False,index=v.index)).eq(True)
        table(v[mask],base+['4H RVOL','Early momentum breakout','Retest reference','Evidence'],'early_rallies')
    with tabs[2]:
        st.subheader('Profit booking reference zones')
        st.caption('Historical overhead resistance, not a prediction or position-specific sell instruction.')
        if 'TP1 upside %' in v:
            distance=st.slider('Maximum distance to first resistance (%)',1,30,10)
            table(v[v['TP1 upside %'].between(0,distance)],base+['TP1','TP2','TP3','TP1 upside %','Sell zone low','Sell zone high'],'profit_zones')
        else: st.info('No resistance data available.')
    with tabs[3]:
        st.subheader('Potential market tops and downside warnings')
        mask=v.Signal.eq('EXIT REVIEW') | v.get('Daily upper sweep',pd.Series(False,index=v.index)).eq(True) | v.get('4H support failure',pd.Series(False,index=v.index)).eq(True)
        table(v[mask],base+['Daily upper sweep','4H support failure','Market condition','Support 1','Support 2','Evidence'],'market_tops')

@st.cache_data(ttl=900)
def fundamentals(ids):
    r=requests.get('https://api.coingecko.com/api/v3/coins/markets',params={'vs_currency':'usd','ids':','.join(ids),'per_page':250},timeout=20)
    r.raise_for_status()
    return pd.DataFrame(r.json())

def research():
    st.subheader('Long-term investment candidates')
    st.caption('Research shortlist, not investment approval. Exact CoinGecko IDs required; no ticker guessing.')
    ids=st.text_input('CoinGecko IDs (comma separated)', 'bitcoin,ethereum,solana,chainlink,aave')
    if st.button('Load fundamental market metrics'):
        try:
            d=fundamentals(tuple(dict.fromkeys(x.strip() for x in ids.split(',') if x.strip())))
            st.session_state['fundamental_snapshot']=d
        except Exception as e: st.error(str(e))
    d=st.session_state.get('fundamental_snapshot')
    if d is not None and not d.empty:
        cols=['id','name','current_price','market_cap','fully_diluted_valuation','total_volume','circulating_supply','total_supply','max_supply','last_updated']
        d=d[[c for c in cols if c in d]].copy()
        if 'fully_diluted_valuation' in d and 'market_cap' in d:
            d['FDV / cap']=d.fully_diluted_valuation/d.market_cap.where(d.market_cap>0)
        st.dataframe(d,hide_index=True)
    st.caption('Adoption, revenue, security, governance and future unlocks require sourced research. Missing evidence blocks investment approval.')
    review=st.data_editor(pd.DataFrame(columns=['CoinGecko ID','Adoption / revenue evidence','Security / governance evidence','Unlock evidence','Source URL','Research conclusion']),num_rows='dynamic',key='longterm_review')
    st.download_button('Export research notes',review.to_csv(index=False),'longterm_research.csv')
    st.caption('Notes are session-only.')
