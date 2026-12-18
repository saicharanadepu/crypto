from pathlib import Path
import time
import requests
import pandas as pd
import streamlit as st
from engine import BASES,markets,candles,analyze
from zones import zones
from intelligence import intelligence
from timeframes import multi
from opportunities import extra, opportunities, research
from providers import AUTO, PROVIDERS, Router
st.set_page_config(page_title='Crypto Wealth Intelligence 2029',layout='wide',initial_sidebar_state='collapsed')
import re
original=Path(__file__).with_name('pairs.txt').read_text().upper().split()
invalid=[p for p in original if not re.fullmatch(r'[A-Z0-9]+USDT',p)]
if invalid:
    st.warning(f'Ignoring {len(invalid)} invalid watchlist entries.')
pairs=list(dict.fromkeys([p for p in original if p not in invalid]+['BTCUSDT','ETHUSDT','SOLUSDT','LINKUSDT','AAVEUSDT']))
from coindcx_universe import load as load_coindcx, universe as expand_coindcx
@st.cache_data(ttl=3600,max_entries=1,show_spinner=False)
def coindcx_catalog():
    return load_coindcx()

st.markdown("""<style>
.stApp,[data-testid="stHeader"]{background:#0B1120;color:#F8FAFC;font-family:"Segoe UI",Arial,sans-serif}
.stApp button,.stApp input,.stApp textarea,.stApp select{font-family:"Segoe UI",Arial,sans-serif}
[data-testid="stSidebar"]{background:#101827;border-right:1px solid #334155}
[data-testid="stMainBlockContainer"]{max-width:1680px;width:100%;padding:3.75rem clamp(12px,1.5vw,24px) 1rem}
[data-testid="stVerticalBlock"],[data-testid="stHorizontalBlock"]{gap:10px}
h1,h2,h3,.section-heading{color:#F8FAFC;font-weight:700;letter-spacing:0}
[data-testid="stMarkdownContainer"] p,[data-testid="stWidgetLabel"] p{font-size:15px;line-height:1.45;color:#F8FAFC}
[data-testid="stCaptionContainer"] p{font-size:13px;color:#B8C5D6!important}
.hero,.market-tile,[data-testid="stMetric"],[data-testid="stExpander"],[data-testid="stVerticalBlockBorderWrapper"]{background:#151E2E;border:1px solid #334155;border-radius:12px;padding:12px;color:#F8FAFC}
.hero h1{font-size:30px;margin:4px 0}.hero p{color:#B8C5D6}.eyebrow,.overview-kicker{color:#60A5FA;font-size:13px;font-weight:600}
.market-summary{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px}
.market-tile small,.market-tile span{display:block;color:#B8C5D6;font-size:13px}.market-tile strong{display:block;font-size:26px;color:#F8FAFC}
.market-tile.green{border-top:3px solid #34d399}.market-tile.red{border-top:3px solid #fb7185}.market-tile.amber{border-top:3px solid #fbbf24}.market-tile.blue{border-top:3px solid #60A5FA}
[data-testid="stMetricValue"]{color:#F8FAFC;font-size:26px;overflow-wrap:anywhere}
.stButton button,.stDownloadButton button,[data-baseweb="select"]>div,[data-baseweb="input"],[data-baseweb="base-input"]{background:#151E2E;color:#F8FAFC;border-color:#334155;border-radius:9px}
.stButton button[kind="primary"]{background:#23334B;color:#F8FAFC;border-color:#60A5FA}
.stTabs [data-baseweb="tab-list"]{gap:6px;flex-wrap:wrap}.stTabs [data-baseweb="tab"]{background:#151E2E;color:#F8FAFC;border:1px solid #334155;border-radius:8px;padding:8px 12px}.stTabs [aria-selected="true"]{background:#23334B;border-color:#60A5FA}
[data-testid="stTable"] th,[data-testid="stTable"] td{padding:8px 12px;border-bottom:1px solid #334155;color:#F8FAFC}[data-testid="stTable"] th{background:#23334B}
[data-testid="stDataFrame"],[data-testid="stPlotlyChart"]{border:1px solid #334155;border-radius:10px;overflow:hidden}
.brand-lockup{display:flex;align-items:center;gap:12px;padding:8px 0 14px;border-bottom:1px solid #334155}.brand-symbol{width:44px;height:44px;flex:0 0 44px;border-radius:10px;background:#23334B;display:flex;align-items:center;justify-content:center}.brand-name{font-size:19px;font-weight:700;color:#F8FAFC}.brand-subtitle{font-size:11px;color:#B8C5D6}
[class*="st-key-nav_"] button{width:100%;justify-content:center;min-height:34px;text-align:center;font-weight:600}
[class*="st-key-nav_"] button p{font-size:15px}
a{color:#60A5FA}
@media(max-width:800px){[data-testid="stHorizontalBlock"]{flex-wrap:wrap}[data-testid="stHorizontalBlock"]>[data-testid="stColumn"]{flex:1 1 220px;min-width:0}}
</style>""",unsafe_allow_html=True)
valid_pages=['Overview','BTC Intelligence','ETH Intelligence','SOL Intelligence','ZEC Intelligence','XAU Intelligence','Altcoin Rotation','Opportunities','My Portfolio','Research Desk']
aliases={'Coin Opportunities':'Opportunities','Coin Research':'Altcoin Rotation','Events & Unlocks':'Altcoin Rotation','News':'Research Desk','Risk Management':'My Portfolio','Mover Reversal':'Opportunities'}
requested=st.query_params.get('page','Overview')
requested=aliases.get(requested,requested)
st.session_state['main_navigation']=requested if requested in valid_pages else 'Overview'
def navigate(dest):
    st.session_state['main_navigation']=dest
    if dest=='BTC Intelligence' and 'asset_workspace_selection' in st.session_state:
        dest=st.session_state['asset_workspace_selection']+' Intelligence'
        st.session_state['main_navigation']=dest
    st.query_params['page']=dest
for col, (destination, glyph, label) in zip(st.columns(6), [('Overview','▦','Market Command Center'),('BTC Intelligence','₿','Asset Intelligence'),('Altcoin Rotation','◎','Altcoin Rotation'),('Opportunities','↗','Opportunity Scanner'),('My Portfolio','▣','My Portfolio'),('Research Desk','⌘','Research & Learning')]):
    col.button(f'{glyph}   {label}',key='nav_'+destination,use_container_width=True,type='primary' if st.session_state['main_navigation']==destination or (destination=='BTC Intelligence' and st.session_state['main_navigation'] in ('ETH Intelligence','SOL Intelligence','ZEC Intelligence','XAU Intelligence')) else 'secondary',on_click=navigate,args=(destination,))
asset_pages={"BTC Intelligence":"BTC","ETH Intelligence":"ETH","SOL Intelligence":"SOL","ZEC Intelligence":"ZEC","XAU Intelligence":"XAU"}
active_page=st.session_state.get("main_navigation")
if active_page == 'Altcoin Rotation':
    view = st.segmented_control('Altcoin workspace', ['Rotation','Altcoin Asset Intelligence','Altcoin Performance','Strategy Configuration','Pattern Intelligence'], default='Rotation', key='altcoin_workspace')
    if view == 'Pattern Intelligence':
        from pattern_workspace import render
        render()
        st.stop()
    if view == 'Strategy Configuration':
        from strategy_configuration import render
        render()
        st.stop()
    if view == 'Altcoin Performance':
        from altcoin_performance import render
        render()
        st.stop()
    if view == 'Altcoin Asset Intelligence':
        from altcoin_asset_intelligence import render
        render()
        st.stop()
if active_page in asset_pages:
    assets=list(asset_pages.values())
    if "asset_workspace_selection" not in st.session_state:
        st.session_state["asset_workspace_selection"]=asset_pages[active_page]
    def change_asset():
        navigate(st.session_state["asset_workspace_selection"]+" Intelligence")
    chosen=st.selectbox("Asset Intelligence",assets,format_func=lambda x: {"BTC":"BTC — Bitcoin","ETH":"ETH — Ethereum","SOL":"SOL — Solana","ZEC":"ZEC — Zcash","XAU":"XAU — Gold"}[x],key="asset_workspace_selection",on_change=change_asset)
    st.session_state["main_navigation"]=chosen+" Intelligence"
    workspace=st.segmented_control("Asset workspace",(["Intelligence","Backtesting","Pattern Matcher"] if chosen=="BTC" else ["Intelligence","Backtesting"]),default="Intelligence",key="asset_backtesting_workspace")
    if workspace=="Pattern Matcher" and chosen=="BTC":
        from btc_pattern_matcher import render as render_matcher
        render_matcher()
        st.stop()
    if workspace=="Backtesting":
        if chosen=="BTC":
            from backtesting_lab.app import render as render_backtesting
            render_backtesting()
        else:
            st.info("Backtesting is currently enabled for BTC/USD only. Select BTC to continue.")
        st.stop()
    if chosen!="BTC":
        from eth_intelligence import render as render_asset
        render_asset(chosen)
        st.stop()
contracts,contract_errors=coindcx_catalog()
pairs=expand_coindcx(pairs,contracts)

import streamlit.components.v1 as cherry_components
btc_page_header=st.session_state.get('main_navigation','Overview')=='BTC Intelligence'
header_title="Bitcoin Intelligence" if btc_page_header else "Crypto Wealth Intelligence"
st.markdown("""<style>.cherry-page-hero{box-sizing:border-box;padding:5px 12px;margin:0;background:radial-gradient(ellipse at 90% 100%,#10405b 0%,transparent 55%),linear-gradient(120deg,#061827,#09283c);border:1px solid #38bdf8;border-radius:16px;color:#F8FAFC}.cherry-page-hero .brandline{display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;color:#22d3ee;font-size:13px;letter-spacing:1px}.cherry-page-hero h1{font-size:clamp(19px,2vw,25px);padding:0;margin:3px 0;color:#F8FAFC!important}.cherry-page-hero .flow{height:4px;border-radius:8px;background:linear-gradient(90deg,#60A5FA,#B5BDF9,#34d399,#60A5FA);background-size:200% 100%;animation:cherryHeaderFlow 3s linear infinite;margin-top:3px}@keyframes cherryHeaderFlow{to{background-position:200% 0}}@media(prefers-reduced-motion:reduce){.cherry-page-hero .flow{animation:none}}</style>""",unsafe_allow_html=True)
if not btc_page_header:
    st.markdown(f'<div class="cherry-page-hero"><div class="brandline"><b>CHERRY CRYPTO / 2029</b><span>RESEARCH TERMINAL</span></div><h1>{"₿ " if btc_page_header else ""}{header_title}</h1><div class="flow"></div></div>',unsafe_allow_html=True)
if btc_page_header:
    st.markdown("""<style>[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"], .st-key-btc_compact_toolbar [data-testid="stVerticalBlock"]{gap:.35rem!important}.st-key-btc_compact_toolbar button{min-height:32px!important}.st-key-btc_workspace_view button[aria-pressed="true"],.st-key-btc_workspace_view button[aria-checked="true"]{background:#12384b!important;color:#67e8f9!important;box-shadow:inset 0 -2px #67e8f9}</style>""",unsafe_allow_html=True)
from market_alerts import render_alerts
if st.session_state.get('main_navigation','Overview')=='BTC Intelligence':
    with st.container(key="btc_compact_toolbar"):
        title_col, refresh_col, alerts_col, settings_col=st.columns([5,1.5,2,1.5],vertical_alignment="center")
        with title_col:
            st.segmented_control("Bitcoin workspace",["Overview","Market & sentiment","Cycle outlook","Strategy lab","Performance","Strategy Configuration"],default="Overview",key="btc_workspace_view",label_visibility="collapsed")
        if refresh_col.button("↻ Refresh BTC",key="btc_top_refresh"):
            st.session_state["btc_toolbar_refresh"]=True
        with alerts_col:
            render_alerts()
else:
    title_col, alerts_col, settings_col=st.columns([6,2,1.5],vertical_alignment='center')
    title_col.caption('Spot research only • Closed-candle screening • No automatic execution')
    with alerts_col:
        render_alerts()
settings_menu=settings_col.popover('⚙ Settings',use_container_width=True)
with settings_menu:
    with st.expander('Data settings'):
        provider=st.selectbox('Public data provider',[AUTO,*PROVIDERS])
        if st.button('Test API connection'):
            router=Router(provider)
            for name,items in router.catalogs.items(): st.success(f'{name}: {len(items)} USDT spot pairs')
            for name,error in router.errors.items(): st.warning(f'{name}: {error}')
    with st.expander('CoinDCX Futures universe'):
        st.write(f'{len(contracts)} contract / margin records')
        st.caption('Spot scanner uses provisional USDT ticker mappings, not futures candles.')
        for error in contract_errors: st.warning(error)
        if contracts and st.checkbox('Show contract catalog and export',key='show_contract_catalog'):
            catalog=pd.DataFrame(contracts).drop_duplicates()
            st.dataframe(catalog,hide_index=True)
            st.download_button('Download CoinDCX contracts',catalog.to_csv(index=False),'coindcx_futures.csv')
        if st.button('Refresh CoinDCX listings'):
            coindcx_catalog.clear()
            st.rerun()
from scan_worker import ScanWorker
@st.cache_resource
def shared_scan_worker(version):
    return ScanWorker()
worker=shared_scan_worker('v4-trend-direction-1')
@st.fragment(run_every=3)
def scan_status():
    running,progress,result,error=worker.state()
    if st.button('Scan live market',type='primary',disabled=running,key='background_scan_start'):
        worker.start(provider,pairs)
        running,progress,result,error=worker.state()
    if running:
        done,total,pair=progress
        st.progress(done/max(total,1),text=f'Scanning {pair} · {done}/{total}')
        preview=worker.preview() if callable(getattr(worker,'preview',None)) else None
        if preview is not None:
            frame,count,n,elapsed=preview
            valid=frame[frame.Signal.ne('NO DATA')]
            st.caption(f'{len(valid)} validated · {count}/{n} completed · {elapsed:.0f}s elapsed')
            with st.expander('Live scan preview'):
                cols=[c for c in ['Pair','Signal','SMC stage','Analysis cache'] if c in valid]
                st.dataframe(valid[cols].tail(15),hide_index=True,use_container_width=True)
    elif error: st.warning(error)
    elif result: st.caption('Latest live scan: '+result[1])
    if result and st.session_state.get('worker_stamp')!=result[1]:
        st.session_state['result']=(result[0],result[1])
        st.session_state['provider']=result[2]
        st.session_state['worker_stamp']=result[1]
        st.rerun()
with settings_menu:
    st.markdown('**Market scanner**')
    scan_status()
@st.cache_data(ttl=300,max_entries=16,show_spinner=False)
def background_snapshot(symbols):
    r=requests.get('https://raw.githubusercontent.com/saicharanadepu/crypto/main/data/latest.json',timeout=10)
    r.raise_for_status()
    data=r.json()
    frame=pd.DataFrame(data['rows'])
    if not {'Pair','Signal'}.issubset(frame.columns) or frame.Pair.duplicated().any(): raise ValueError('Invalid snapshot schema')
    frame=frame.set_index('Pair').reindex(symbols).reset_index()
    missing=frame.Signal.isna()
    frame.loc[missing,'Signal']='NO DATA'
    frame.loc[missing,'Evidence']='New watchlist pair; awaiting next scan'
    stamp=pd.Timestamp(data['timestamp'])
    if stamp.tzinfo is None or stamp>pd.Timestamp.now(tz='UTC'): raise ValueError('Invalid snapshot timestamp')
    return frame,stamp.isoformat()
with settings_menu:
    refresh_background=st.button('Refresh background results',use_container_width=True)
if refresh_background:
    background_snapshot.clear()
    st.session_state.pop('result',None)
    st.session_state.pop('worker_stamp',None)
try:
    bg=background_snapshot(tuple(pairs))
except Exception as exc:
    bg=None
    st.caption(f'Background snapshot unavailable: {exc}')
st.session_state['background_health'] = {'label':'Market scanner unavailable','color':'#fb7185'}
if bg:
    age=(pd.Timestamp.now(tz='UTC')-pd.Timestamp(bg[1])).total_seconds()/3600
    from html import escape as cherry_escape
    covered=int((bg[0].Signal!="NO DATA").sum())
    coverage=100*covered/max(1,len(pairs))
    status="STALE" if age>0.5 or age<0 else ("DELAYED" if age>1/3 else "FRESH")
    color={"STALE":"#fb7185","DELAYED":"#fbbf24","FRESH":"#34d399"}[status]
    if st.session_state.get('main_navigation','Overview')=='BTC Intelligence':
        st.session_state['background_health'] = {'label': f'Market scanner {status.lower()} · {age:.1f}h', 'color': color}
    else:
        cherry_components.html(f"""<style>body{{margin:0;background:#0B1120;color:#F8FAFC;font:13px Segoe UI,Arial,sans-serif}}main{{padding:14px;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}}article{{background:#151E2E;border:1px solid #475569;border-radius:12px;padding:12px}}strong{{display:block;font-size:20px;margin:8px 0;color:#60A5FA}}small{{color:#D5DFEC}}.track{{height:5px;background:#334155;border-radius:5px;overflow:hidden}}.fill{{height:100%;background:#34d399;animation:reveal 1s ease-out}}@keyframes reveal{{from{{opacity:.2}}}}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style><main><article><small>BACKGROUND SCANNER</small><strong style="color:{color}">{status}</strong><small>{ "Scheduled scan overdue — check workflow" if status=="STALE" else "15-minute schedule; 20-minute freshness limit" }</small></article><article><small>SNAPSHOT AGE</small><strong>{age:.1f} hours</strong><small>{cherry_escape(str(bg[1]))}</small></article><article><small>MARKET COVERAGE</small><strong>{covered}/{len(pairs)}</strong><div class="track"><div class="fill" style="width:{min(100,coverage):.2f}%"></div></div><small>{coverage:.1f}%</small></article></main>""",height=155,scrolling=True)
    if age>0.5 and st.session_state.get('main_navigation','Overview')!='BTC Intelligence': st.warning('Background results are stale. Check scheduled workflow status.')
else:
    if st.session_state.get('main_navigation','Overview')!='BTC Intelligence':
        st.info('No saved market snapshot yet. Use Scan live market to retrieve data now, or run the background workflow.')
if 'result' in st.session_state:
    df,stamp=st.session_state['result']
    if st.session_state.get('main_navigation','Overview')!='BTC Intelligence': st.caption(f'Source: {st.session_state["provider"]} | Scan UTC: {stamp}')
elif bg is not None:
    df,stamp=bg
    if st.session_state.get('main_navigation','Overview')!='BTC Intelligence': st.caption('Showing saved background market results (Auto Multi-Exchange).')
else: df=pd.DataFrame({'Pair':pairs,'Signal':'NO DATA','Evidence':'Awaiting scan'})
covered=int(df.Signal.ne('NO DATA').sum())
tiles=[('Tracked assets',len(pairs),'Research universe','blue'),('Analyzed',covered,f'{covered/len(pairs):.0%} coverage','blue'),('Bullish momentum',int(df.Signal.eq('RALLY WATCH').sum()),'Technical momentum','green'),('Potential bottoms',int(df.Signal.eq('REVERSAL WATCH').sum()),'Reversal watch','amber'),('Support breakdowns',int(df.Signal.eq('EXIT REVIEW').sum()),'Downside risk','red')]
if st.session_state.get('main_navigation','Overview')=='Overview':
    st.markdown('<div class="overview-kicker">MARKET OVERVIEW</div><div class="market-summary">'+''.join(f'<div class="market-tile {color}"><small>{label}</small><strong>{value if covered or label in ("Tracked assets","Analyzed") else "—"}</strong><span>{note}</span></div>' for label,value,note,color in tiles)+'</div>',unsafe_allow_html=True)
labels={'RALLY WATCH':'Bullish Momentum','REVERSAL WATCH':'Potential Bottom','EXIT REVIEW':'Support Breakdown','WAIT':'No Confirmed Setup','NO DATA':'Insufficient Market Data'}
actions={'RALLY WATCH':'Check buy confirmation','REVERSAL WATCH':'Watch for reversal confirmation','EXIT REVIEW':'Reassess existing position','WAIT':'Wait for confirmation','NO DATA':'Verify market availability'}
df=df.copy()
df['Market condition']=df.Signal.map(labels).fillna(df.Signal)
if 'Trend Direction' not in df: df['Trend Direction']='Refresh scan'
df['Trend Direction']=df['Trend Direction'].fillna('Refresh scan')
df.loc[df.Signal.eq('NO DATA'),'Trend Direction']='Unavailable'
df['Potential action']=df.Signal.map(actions).fillna('Review evidence')
sections={
    'Overview':['Market scanner'],
    'BTC Intelligence':['BTC Macro Cycles'],
    'Altcoin Rotation':['Rotation overview','Coin research','Long-Term Candidates','Unlock Intelligence'],
    'Opportunities':['Integrated Opportunities','Timeframe opportunities','Buy & sell zones','Intelligence lab','Mover Reversal Intelligence'],
    'My Portfolio':['Portfolio tracker','Risk calculator'],
    'Research Desk':['Technical glossary','Research queries','Data health','Decision calendar','Market News','Coin News & Alerts','Technical alerts']
}
section=st.session_state.get('main_navigation','Overview')
if section=="BTC Intelligence" and st.session_state.get("btc_workspace_view")=="Strategy Configuration":
    from strategy_configuration import render
    render()
    st.stop()
options=sections[section]
if section=='Altcoin Rotation':
    page=st.radio('Altcoin Rotation',options,horizontal=True,key='altcoin_frame_nav',label_visibility='collapsed')
elif len(options)>1:
    page=st.selectbox('Explore '+section,options,key='subnav_'+section)
else: page=options[0]
if section=="BTC Intelligence":
    st.markdown("""<style>
    .stApp,[data-testid="stHeader"]{background:#0B1120!important;color:#F8FAFC!important}
    [data-testid="stSidebar"]{background:#101827!important;border-color:#334155!important;color:#F8FAFC!important}
    [data-testid="stSidebar"] :is(p,label,summary,h1,h2,h3,h4,small,span){color:#D5DFEC!important}
    [class*="st-key-nav_"] button[kind="secondary"]{background:#151E2E!important;border:1px solid #334155!important;color:#F8FAFC!important}
    [class*="st-key-nav_"] button[kind="primary"]{background:#23334B!important;border:1px solid #60A5FA!important;box-shadow:inset 3px 0 #60A5FA;color:#fff!important}
    [class*="st-key-nav_"] button[kind="primary"] p{color:#93C5FD!important}
    [class*="st-key-nav_"] button:hover{background:#334155!important;border-color:#B5BDF9!important}
    [data-testid="stSidebar"] [data-baseweb="select"]>div{background:#151E2E!important;color:#F8FAFC!important;border-color:#475569!important}
    [data-testid="stSidebar"] [data-testid="stExpander"]{background:#151E2E!important;border-color:#475569!important}
    [data-testid="stSidebar"] button[kind="secondary"]{background:#151E2E!important;color:#F8FAFC!important;border-color:#475569!important}
    [data-testid="stSidebar"] button:disabled{opacity:.55!important;background:#151E2E!important;color:#B8C5D6!important}
    [data-testid="stSidebar"] button[kind="primary"]:not([disabled]){border-color:#60A5FA!important}
    [data-testid="stSidebar"] svg{color:#B8C5D6!important}
    [data-testid="stSidebar"] hr{border-color:#334155!important}
    [data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:.65rem}
    [data-testid="stSidebar"] [class*="brand"]{color:#F8FAFC!important}
    [data-testid="stMainBlockContainer"]{padding:3.75rem clamp(12px,1.5vw,24px) 1rem!important;max-width:1680px!important;width:100%!important;margin-inline:auto!important;box-sizing:border-box}
    [data-testid="stMain"] [data-testid="stVerticalBlock"]{gap:10px}
    [data-testid="stMain"] [data-testid="stHorizontalBlock"]{gap:10px}
    [data-testid="stMain"] [data-testid="stColumn"]{min-width:0}
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] p{font-size:15px;line-height:1.45}
    [data-testid="stMain"] [data-testid="stCaptionContainer"] p{font-size:13px;line-height:1.4;color:#D5DFEC!important}
    [data-testid="stMain"] h2{font-size:22px;letter-spacing:0;padding:4px 0}
    [data-testid="stMain"] h3{font-size:19px;letter-spacing:0;padding:4px 0}
    [data-testid="stMain"] button p,[data-testid="stMain"] summary p{font-size:15px;font-weight:600}
    [data-testid="stMain"] [data-baseweb="select"]>div{background:#151E2E!important;color:#F8FAFC!important;border-color:#475569!important}
    [data-testid="stMain"] [data-baseweb="select"] input{color:#F8FAFC!important}
    [data-testid="stMain"] .cherry-flow-panel{min-width:0;max-width:100%;font-family:"Segoe UI",Arial,sans-serif}
    [data-testid="stMain"] [data-testid="stAlert"]{background:#302719!important;border:1px solid #a16207;border-radius:10px}
    [data-testid="stMain"] [data-testid="stAlert"] p{color:#fde68a!important}
    [data-testid="stMain"] h1,[data-testid="stMain"] h2,[data-testid="stMain"] h3,[data-testid="stMain"] p,[data-testid="stMain"] label,[data-testid="stMain"] summary{color:#F8FAFC!important}
    [data-testid="stCaptionContainer"] p{color:#B8C5D6!important}
    [data-testid="stExpander"],[data-testid="stVerticalBlockBorderWrapper"]{background:#151E2E!important;border-color:#334155!important}
    [data-testid="stMetric"],[data-testid="stMain"] button:not([kind="primary"]){background:#151E2E!important;color:#F8FAFC!important;border-color:#475569!important}
    [data-testid="stMain"] a{color:#93C5FD!important}
    [data-testid="stRadio"] [role="radiogroup"]{gap:10px;flex-wrap:wrap}
    [data-testid="stRadio"] label{background:#151E2E;border:1px solid #334155;border-radius:10px;padding:8px 12px}
    [data-testid="stRadio"] label:has(input:checked){border-color:#B5BDF9;background:#23334B}
    [data-testid="stMain"] iframe{border:0!important}
    </style>""",unsafe_allow_html=True)
else:
    st.markdown(f'<div class="section-heading">{section}</div>',unsafe_allow_html=True)
if page=="Market scanner":
    from v5_overview import render as render_v5
    render_v5(df)
    st.subheader('Market opportunities & risk radar')
    st.caption('Market condition describes observed evidence; potential action is a research step, not an order.')
    focus=st.radio('Focus', ['All assets','Bullish momentum','Potential bottoms','Support breakdowns','Waiting / unavailable'],horizontal=True)
    focus_map={'Bullish momentum':['RALLY WATCH'],'Potential bottoms':['REVERSAL WATCH'],'Support breakdowns':['EXIT REVIEW'],'Waiting / unavailable':['WAIT','NO DATA']}
    with st.container(border=True):
        left,right=st.columns([1,2])
        with left: q=st.text_input('Search pair',placeholder='Search BTC, ETH, MOVE...')
        with right: choices=st.multiselect('Signal filter',sorted(df['Market condition'].unique()),default=sorted(df['Market condition'].unique()))
    view=df[df.Pair.str.contains(q,case=False,regex=False)&df['Market condition'].isin(choices)]
    if focus in focus_map: view=view[view.Signal.isin(focus_map[focus])]
    if 'Score' in view: view=view.sort_values('Score',ascending=False)
    st.caption(f'{len(view)} matching assets. Select a row, then open Coin research.')
    if 'Data source' in df:
        st.caption('Coverage by provider: '+', '.join(f'{k}: {v}' for k,v in df['Data source'].fillna('Unavailable').value_counts().items()))
    order=['Pair','Data source','Data status','Market condition','Potential action','Trend Direction','Score','Daily close','4H RVOL','Retest reference','Evidence']
    view=view[[k for k in order if k in view.columns]]
    def condition_style(v):
        return {'Bullish Momentum':'color:#34d399;font-weight:700','Potential Bottom':'color:#fbbf24;font-weight:700','Support Breakdown':'color:#fb7185;font-weight:700'}.get(v,'')
    styled=view.style.apply(lambda row: ['background-color: #101827' if i%2 else 'background-color: #151E2E' for i in [view.index.get_loc(row.name)]*len(row)],axis=1).map(condition_style,subset=['Market condition']).map(lambda v: {'Bullish':'color:#34d399;font-weight:700','Bearish':'color:#fb7185;font-weight:700','Mixed / transition':'color:#fbbf24;font-weight:700'}.get(v,''),subset=['Trend Direction']).map(lambda v:'font-weight: 600; color: #F8FAFC',subset=['Pair'])
    selection=st.dataframe(styled,on_select='rerun',selection_mode='single-row',key='market_coin_select',use_container_width=True,hide_index=True,row_height=44,column_config={'Pair':st.column_config.TextColumn('Asset / Pair',width='small'),'Market condition':st.column_config.TextColumn('Market condition',width='medium'),'Score':st.column_config.ProgressColumn('Technical score',min_value=0,max_value=100,format='%d')})
    if st.checkbox('Prepare full scan CSV',key='prepare_scan_csv'):
        st.download_button('Export scan',df.to_csv(index=False),'signals.csv')
    if selection.selection.rows: st.session_state['selected_market_coin']=view.iloc[selection.selection.rows[0]].Pair
    st.warning('Watch signals are technical screening only. Verify identity, liquidity, fundamentals, unlocks and risk/reward. Score is not a probability.')
if section=="Altcoin Rotation":
    with st.container(border=True):
        if page=="Rotation overview":
            from rotation_overview import render
            render(df, bg[1] if bg else None)
        elif page=="Unlock Intelligence":
            from unlocks import render
            render()
        elif page=="Coin research":
            from coin_detail import render as render_coin
            render_coin(pairs,provider,st.session_state.get('selected_market_coin'))
        elif page=="Long-Term Candidates":
            research()

if page=="Risk calculator":
    capital=st.number_input('Capital (INR)',min_value=1.0,value=500000.0)
    risk=st.number_input('Risk budget (%)',min_value=0.1,max_value=5.0,value=0.5)
    entry=st.number_input('Entry price',min_value=0.0,value=100.0)
    stop=st.number_input('Invalidation price',min_value=0.0,value=90.0)
    target=st.number_input('Target price',min_value=0.0,value=120.0)
    if 0<stop<entry<target:
        st.metric('Illustrative maximum allocation (INR)',f'{min(capital,capital*risk/100*entry/(entry-stop)):,.2f}')
        st.metric('Reward / risk',f'{(target-entry)/(entry-stop):.2f}')
    else: st.warning('For a long scenario require 0 < stop < entry < target.')
    st.caption('Hypothetical sizing only; excludes fees, gaps and slippage. Inputs remain in session.')

if page in ("Market News","Coin News & Alerts"):
    from news import headlines
    from market_alerts import assess, classify, analyze, LABELS
    @st.fragment(run_every=300)
    def render_news():
        from email.utils import parsedate_to_datetime
        @st.cache_data(ttl=300,max_entries=1,show_spinner=False)
        def load_news(version=2): return headlines()
        if st.button('Refresh news'): load_news.clear()
        rows,errors=load_news(2)
        if errors:
            with st.expander("Source health"):
                for error in errors: st.caption(error)
        news_df=pd.DataFrame(rows,columns=['Source','Headline','Published','URL'])
        def parse_date(v):
            try: return pd.Timestamp(parsedate_to_datetime(v)).tz_convert('UTC')
            except Exception: return pd.NaT
        news_df['Published UTC']=news_df.Published.map(parse_date)
        news_df=news_df.drop_duplicates('URL').sort_values('Published UTC',ascending=False)
        if page=="Market News":
            st.subheader('Latest crypto market headlines')
            query=st.text_input('Search headlines')
            if query: news_df=news_df[news_df.Headline.str.contains(query,case=False,regex=False)]
        else:
            st.subheader('Coin-specific news and watchlist alerts')
            aliases={'BTCUSDT':'Bitcoin','ETHUSDT':'Ethereum','SOLUSDT':'Solana','LINKUSDT':'Chainlink','AAVEUSDT':'Aave','MOVEUSDT':'Movement Network','PIPPINUSDT':'Pippin','BULLAUSDT':'Bulla'}
            chosen=st.multiselect('Watchlist assets',pairs,default=[p for p in ['MOVEUSDT','PIPPINUSDT','CHIPUSDT'] if p in pairs],key='news_watchlist')
            custom=st.text_input('Additional full project name or keyword')
            terms=[aliases[p] for p in chosen if p in aliases]
            if custom.strip(): terms.append(custom.strip())
            missing=[p for p in chosen if p not in aliases]
            if missing: st.caption('Full project name required for: '+', '.join(missing))
            def matches(title):
                return ', '.join(t for t in terms if re.search(r'(?<!\w)'+re.escape(t)+r'(?!\w)',str(title),re.I))
            news_df['Matched keyword']=news_df.Headline.map(matches)
            news_df=news_df[news_df['Matched keyword']!='']
            st.metric('Matching headlines',len(news_df))
            st.caption('In-app alerts only. Keyword matches require identity verification; no external push delivery is configured.')
        news_df['Impact score']=news_df.Headline.map(lambda t: analyze(t)['impact'])
        news_df['Direction']=news_df.Headline.map(lambda t: analyze(t)['direction'])
        news_df['Category']=[', '.join(classify(t,src)[0]) or 'Other' for t,src in zip(news_df.Headline,news_df.Source)]
        news_df['Rationale']=news_df.Headline.map(lambda t: assess(t)[1])
        cols=st.columns(6)
        for col,label in zip(cols,LABELS):
            col.metric(label,int((news_df.Direction==label).sum()))
        direction=st.selectbox('News impact',['All']+LABELS)
        if direction!='All': news_df=news_df[news_df.Direction==direction]
        category=st.selectbox('News category',['All']+sorted({c for v in news_df.Category for c in v.split(', ')}))
        if category!='All': news_df=news_df[news_df.Category.map(lambda v: category in v.split(', '))]
        if news_df.empty: st.info('No matching headlines in the retrieved feeds. This does not mean there is no news.')
        else:
            for _,item in news_df.head(50).iterrows():
                with st.container(border=True):
                    st.markdown('**'+item['Headline']+'**')
                    color='green' if 'Bullish' in item.Direction else 'red' if 'Bearish' in item.Direction else 'gray'
                    st.markdown(f':{color}[{item.Direction}] · Impact {item["Impact score"]}/100')
                    stamp=item['Published UTC']
                    local=stamp.tz_convert('America/Chicago').strftime('%b %d, %Y %I:%M %p %Z') if pd.notna(stamp) else 'Time unavailable'
                    st.caption(f'{item.Source} · {local} · {item.Category}')
                    analysis=analyze(item.Headline)
                    st.caption(f"Confidence {analysis['confidence']}/100 · Affected assets: {analysis['assets']}")
                    st.caption(item.Rationale)
                    st.caption('Technical confirmation: not verified for this event.')
                    st.link_button('Read source',item.URL)
        st.caption('Publisher RSS feeds; refresh every five minutes while connected. Impact is a rule-based estimate, not a trading signal.')
    if page=="Market News":
        from event_calendar import render as render_events
        render_events()
    render_news()
if page=="Decision calendar":
    from event_calendar import render as render_events
    render_events()
    st.caption('Manual verified event intake. No event is an automatic trade instruction.')
    events=st.data_editor(pd.DataFrame(columns=['Date UTC','Pair','Event','Source URL','Unlock % circulating supply','Review']),num_rows='dynamic',key='events_editor',column_config={'Review':st.column_config.SelectboxColumn(options=['Potential Buy Opportunity','Potential Sell / Risk Review','Wait for Confirmation'])})
    st.download_button('Export event calendar',events.to_csv(index=False),'events.csv')
    st.write('Technical opportunity queue (not scheduled future events)')
    st.dataframe(df[df.Signal.isin(['RALLY WATCH','REVERSAL WATCH','EXIT REVIEW'])].drop(columns=['Signal']),hide_index=True)
    st.info('Manual calendar edits are session-only. Automated source coverage is shown above.')

if page=="Buy & sell zones":
    st.subheader('Buy & sell zone intelligence')
    st.caption('Confirmed daily / 4H pivots, ATR bands and closed-candle retests. Spot research only.')
    if 'Zone status' not in df:
        st.info('Run the market scanner to calculate zones.')
    else:
        z=df[df['Zone status'].notna()].copy()
        search=st.text_input('Find asset zones')
        z=z[z.Pair.str.contains(search,case=False,regex=False)]
        mode=st.radio('Zone focus',['All zones','Near buy zone','Confirmed retest','Support breakdown'],horizontal=True)
        if mode=='Near buy zone' and 'Distance to buy %' in z: z=z[z['Distance to buy %'].between(0,3)]
        if mode=='Confirmed retest': z=z[z['Zone status']=='Support retest confirmed']
        if mode=='Support breakdown': z=z[z.Signal=='EXIT REVIEW']
        if 'Reward / risk' in z: z=z.sort_values('Reward / risk',ascending=False,na_position='last')
        st.markdown('#### Support & target ladder')
        if not z.empty and 'Support 1' in z:
            asset=st.selectbox('Inspect price levels',z.Pair.tolist(),key='ladder_asset')
            r=z[z.Pair==asset].iloc[0]
            def fmt(v): return f'{v:.8g}' if pd.notna(v) else 'Not found'
            left,mid,right=st.columns(3)
            with left:
                st.markdown('**Support below price**')
                for i in range(1,4):
                    st.metric(f'S{i}',fmt(r.get(f'Support {i}')))
                    st.caption(str(r.get(f'Support {i} source','Source unavailable — refresh scan')))
                st.caption(str(r.get('Support coverage','Older snapshot — refresh scan')))
                with st.expander('Projected downside references (not confirmed support)'):
                    for i in range(1,4): st.metric(f'{i} ATR below close',fmt(r.get(f'Projected ATR support {i}')))
            with mid:
                st.markdown('**Market reference**')
                st.metric('Last closed 4H price',fmt(r.get('4H close')))
                st.metric('Invalidation',fmt(r.get('Invalidation')))
                st.metric('Reward / risk',fmt(r.get('Reward / risk')))
            with right:
                st.markdown('**Overhead targets**')
                for i in range(1,4):
                    up=r.get(f'TP{i} upside %')
                    st.metric(f'TP{i}',fmt(r.get(f'TP{i}')),f'{up:.2f}% from close' if pd.notna(up) else None,delta_color='off')
        detail=st.checkbox('Show full zone details',key='zone_detail')
        cols=['Pair','Data source','4H close','Support 1','Support 2','Support 3','Support coverage','TP1','TP2','TP3','TP1 upside %','Reward / risk','Zone status']
        if detail: cols += [f'Support {i} source' for i in range(1,4)]+[f'Projected ATR support {i}' for i in range(1,4)]+['Market condition','Buy zone low','Buy zone high','Invalidation','Sell zone low','Sell zone high','Distance to buy %','Next support downside %','TP2 upside %','TP3 upside %','Evidence']
        st.caption('Levels are in USDT. Targets are historical resistance, not guaranteed fills. Missing levels are left blank.')
        st.dataframe(z[[c for c in cols if c in z]],hide_index=True,use_container_width=True)
        if st.checkbox('Prepare CSV export',key='prepare_zones_csv'):
            st.download_button('Export zones',z.to_csv(index=False),'zones.csv')
        st.warning('Zones are historical technical references, not validated entry recommendations. Missing overhead resistance means no target. Check liquidity, unlocks, fees and fundamentals separately.')

if page=="Intelligence lab":
    st.subheader('Intelligence lab')
    st.caption('Evidence-based screening, not a predictive AI model. Missing fundamentals and unlocks block investment confirmation.')
    if 'Daily trend' not in df:
        st.info('Run a fresh market scan to populate intelligence.')
    else:
        v=df[df['Daily trend'].notna()].copy()
        mode=st.radio('Research focus',['All evidence','Bullish divergence','Liquidity sweeps','Range breakouts','Range breakdowns'],horizontal=True)
        filters={'Bullish divergence':'Bullish RSI divergence','Liquidity sweeps':'Daily liquidity sweep','Range breakouts':'Daily range breakout','Range breakdowns':'Daily range breakdown'}
        if mode in filters: v=v[v[filters[mode]].eq(True)]
        v=v.sort_values('Daily RVOL',ascending=False,na_position='last')
        cols=['Pair','Daily trend','Daily RSI','Daily RVOL','Bullish RSI divergence','Daily liquidity sweep','Daily range breakout','Daily range breakdown','Untouched bullish FVG low','Untouched bullish FVG high','Observed low cycles','Median low cycle days','Days since confirmed low']
        st.dataframe(v[cols],hide_index=True)
        if st.checkbox('Prepare CSV export',key='prepare_intelligence_csv'):
            st.download_button('Export intelligence evidence',v.to_csv(index=False),'intelligence.csv')
        st.caption('Cycle statistics use the available daily history only; no forecast or validated probability. FVGs are strictly untouched bullish three-candle gaps.')

if page=="Timeframe opportunities":
    st.subheader('Daily & 4-hour opportunities')
    st.caption('Independent closed-candle technical screens. Fundamentals, liquidity and unlock verification remain separate.')
    if '1D Setup' not in df or '4H Setup' not in df:
        st.info('Run a fresh market scan.')
    else:
        v=df[df['1D Setup'].notna() & df['4H Setup'].notna()].copy()
        a,b,c=st.columns(3)
        a.metric('Daily candidates',int(v['1D Setup'].eq('Technical buy candidate').sum()))
        b.metric('4H candidates',int(v['4H Setup'].eq('Technical buy candidate').sum()))
        c.metric('Both aligned',int(v.Alignment.eq('Both technical candidates').sum()))
        tf=st.radio('Timeframe',['1D','4H','Both aligned'],horizontal=True)
        only=st.checkbox('Only technical buy candidates',value=True)
        if tf=='Both aligned': v=v[v.Alignment.eq('Both technical candidates')]
        elif only: v=v[v[f'{tf} Setup'].eq('Technical buy candidate')]
        q=st.text_input('Search timeframe opportunities')
        v=v[v.Pair.str.contains(q,case=False,regex=False)]
        chosen=['1D','4H'] if tf=='Both aligned' else [tf]
        cols=['Pair']+(['Data source'] if 'Data source' in v else [])+['Alignment']+[f'{t} {k}' for t in chosen for k in ['Setup','Close','Buy low','Buy high','Next support','Next TP','Invalidation','RR at close','RVOL','Evidence']]
        v=v.sort_values(f'{chosen[0]} RR at close',ascending=False,na_position='last')
        st.dataframe(v[cols],hide_index=True,use_container_width=True)
        if st.checkbox('Prepare CSV export',key='prepare_timeframes_csv'):
            st.download_button('Export timeframe opportunities',v[cols].to_csv(index=False),'timeframe_opportunities.csv')
        st.caption('Technical candidate requires bullish trend, sweep/breakout/retest, RVOL >= 1.5 and reward/risk >= 2 at the closed price. No candidate is an automatic buy.')

if page=="Opportunity Hub":
    opportunities(df)

from wealth_modules import portfolio, alerts, research_desk, health
if page=="Portfolio tracker": portfolio(pairs,df)
if page=="Technical alerts": alerts(df)
if page=="Technical glossary":
    from btc_super import render_glossary
    render_glossary()
if page=="Research queries": research_desk(df)
if page=="Data health": health(df)

if page=="Integrated Opportunities":
    from integrated_opportunities import dashboard
    dashboard(df)


if page=='Mover Reversal Intelligence':
    from mover_reversal import render as render_movers
    render_movers(pairs)

if page=='BTC Macro Cycles':
    from btc_intelligence import render as render_btc
    render_btc()
