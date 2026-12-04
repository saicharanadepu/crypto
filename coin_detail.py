import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from providers import Router
from zones import zones
from timeframes import multi
from intelligence import intelligence
from engine import get

@st.cache_data(ttl=900,show_spinner=False)
def load(pair,mode):
    return Router(mode).load(pair)

@st.cache_data(ttl=3600)
def search_coin(symbol):
    return get('https://api.coingecko.com','/api/v3/search',query=symbol)['coins']

@st.cache_data(ttl=3600)
def fundamentals(cid):
    return get('https://api.coingecko.com','/api/v3/coins/'+cid,localization='false',tickers='false',community_data='false',developer_data='false')

def structure(f):
    events=[]; gaps=[]; hi=lo=None; trend=0
    for i in range(4,len(f)):
        j=i-2; w=f.iloc[j-2:j+3]; c=f.iloc[i]; prev=f.iloc[i-1]
        if f.high.iloc[j]==w.high.max(): hi=float(f.high.iloc[j])
        if f.low.iloc[j]==w.low.min(): lo=float(f.low.iloc[j])
        if hi is not None and prev.close<=hi<c.close:
            events.append((i,'Bullish CHoCH' if trend==-1 else 'Bullish BOS' if trend==1 else 'Bullish break',float(c.high),True)); trend=1; hi=None
        elif lo is not None and prev.close>=lo>c.close:
            events.append((i,'Bearish CHoCH' if trend==1 else 'Bearish BOS' if trend==-1 else 'Bearish break',float(c.low),False)); trend=-1; lo=None
        else:
            if hi is not None and c.high>hi and c.close<hi: events.append((i,'Bearish SFP',float(c.high),False))
            if lo is not None and c.low<lo and c.close>lo: events.append((i,'Bullish SFP',float(c.low),True))
        if c.low>f.high.iloc[i-2]: gaps.append((i,float(f.high.iloc[i-2]),float(c.low),True))
        if c.high<f.low.iloc[i-2]: gaps.append((i,float(c.high),float(f.low.iloc[i-2]),False))
    active=[g for g in gaps if (g[0]==len(f)-1 or (f.low.iloc[g[0]+1:].min()>g[2] if g[3] else f.high.iloc[g[0]+1:].max()<g[1]))]
    return events,active

def render(pairs,mode,default=None):
    pair=st.selectbox('Research coin',pairs,index=pairs.index(default) if default in pairs else 0,key='research_coin')
    tf=st.radio('Chart timeframe',['1D','4H'],horizontal=True,key='research_tf')
    if st.button('Load coin intelligence',key='load_coin'): st.session_state['research_loaded']=(pair,mode)
    if st.session_state.get('research_loaded')!=(pair,mode): return
    try: d,h,source,symbol,notes=load(pair,mode)
    except Exception as e: st.error(str(e));return
    f=d if tf=='1D' else h
    m=multi(d,h); z=zones(d,h); intel=intelligence(d,h)
    st.caption(f'{source} | {symbol} | USDT spot | closed candles | identity by ticker')
    a,b,c=st.columns(3)
    a.metric('Closed price',f"{f.close.iloc[-1]:.8g}")
    b.metric('Daily setup',m['1D Setup'])
    c.metric('4H setup',m['4H Setup'])
    x=pd.to_datetime(f.time,unit='ms',utc=True)
    fig=go.Figure(go.Candlestick(x=x,open=f.open,high=f.high,low=f.low,close=f.close,increasing_line_color='#287653',decreasing_line_color='#a54e55',name='Price'))
    for label in ['Next support','Next TP','Invalidation']:
        v=m.get(tf+' '+label)
        if v is not None: fig.add_hline(y=v,line_dash='dot',line_color='#287653' if label=='Next support' else '#946518' if label=='Next TP' else '#a54e55',annotation_text=label)
    lo=m.get(tf+' Buy low'); hi=m.get(tf+' Buy high')
    if lo is not None and hi is not None: fig.add_hrect(y0=lo,y1=hi,fillcolor='#287653',opacity=.12,line_width=0)
    events,gaps=structure(f)
    if st.checkbox('Show SMC overlays',value=True):
        for i,label,y,bull in events[-12:]:
            fig.add_annotation(x=x.iloc[i],y=y,text=label,showarrow=True,arrowhead=1,font=dict(size=10,color='#287653' if bull else '#a54e55'),ay=25 if bull else -25)
        for i,lo,hi,bull in gaps[-5:]:
            fig.add_shape(type='rect',x0=x.iloc[i],x1=x.iloc[-1],y0=lo,y1=hi,fillcolor='#287653' if bull else '#a54e55',opacity=.12,line_width=0)
    fig.update_layout(template='plotly_white',paper_bgcolor='#ffffff',plot_bgcolor='#ffffff',autosize=True,height=500,xaxis_rangeslider_visible=False,margin=dict(l=15,r=15,t=25,b=15))
    st.plotly_chart(fig,use_container_width=True,config={'responsive':True,'displaylogo':False})
    st.bar_chart(pd.Series(f.volume.values,index=x,name='Base volume'))
    st.subheader('Technical evidence')
    st.dataframe(pd.DataFrame([{'Timeframe':t,**{k[len(t)+1:]:v for k,v in m.items() if k.startswith(t+' ')}} for t in ['1D','4H']]),hide_index=True)
    st.dataframe(pd.DataFrame([z]),hide_index=True)
    st.dataframe(pd.DataFrame([intel]),hide_index=True)
    st.caption('SMC uses confirmed two-sided pivots, close breaks, wick sweeps and untouched FVGs. Not validated probabilities; order blocks and MSS are not implemented here.')
    st.subheader('Coin fundamentals')
    try:
        matches=[r for r in search_coin(pair.removesuffix('USDT')) if r['symbol'].upper()==pair.removesuffix('USDT')]
        if not matches: st.info('No exact ticker match in CoinGecko.');return
        options={r['id']:r['name']+' / '+r['id'] for r in matches}
        cid=st.selectbox('Confirm asset identity',list(options),format_func=options.get,index=None,key='fundamental_'+pair)
        if cid is None: return
        data=fundamentals(cid); md=data['market_data']
        st.write(data['name']);st.write(data.get('description',{}).get('en','')[:1500])
        st.dataframe(pd.DataFrame([{'Market cap USD':md.get('market_cap',{}).get('usd'),'FDV USD':md.get('fully_diluted_valuation',{}).get('usd'),'Circulating supply':md.get('circulating_supply'),'Max supply':md.get('max_supply'),'24H volume USD':md.get('total_volume',{}).get('usd')}]),hide_index=True)
    except Exception: st.warning('CoinGecko fundamentals unavailable.')
