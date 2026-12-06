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
st.set_page_config(page_title='Crypto Wealth Intelligence 2029',layout='wide')
import re
original=Path(__file__).with_name('pairs.txt').read_text().upper().split()
invalid=[p for p in original if not re.fullmatch(r'[A-Z0-9]+USDT',p)]
if invalid:
    st.warning(f'Ignoring {len(invalid)} invalid watchlist entries.')
pairs=list(dict.fromkeys([p for p in original if p not in invalid]+['BTCUSDT','ETHUSDT','SOLUSDT','LINKUSDT','AAVEUSDT']))
from coindcx_universe import load as load_coindcx, universe as expand_coindcx
@st.cache_data(ttl=3600,show_spinner=False)
def coindcx_catalog():
    return load_coindcx()
contracts,contract_errors=coindcx_catalog()
pairs=expand_coindcx(pairs,contracts)
with st.sidebar.expander('CoinDCX Futures universe'):
    st.write(f'{len(contracts)} contract / margin records')
    st.caption('Spot scanner uses provisional USDT ticker mappings, not futures candles.')
    for error in contract_errors: st.warning(error)
    if contracts:
        catalog=pd.DataFrame(contracts).drop_duplicates()
        st.dataframe(catalog,hide_index=True)
        st.download_button('Download CoinDCX contracts',catalog.to_csv(index=False),'coindcx_futures.csv')
    if st.button('Refresh CoinDCX listings'):
        coindcx_catalog.clear()
        st.rerun()

st.markdown("""<style>
.stApp {background:#ffffff;color:#263747}
[data-testid="stSidebar"] {background:#f5f7f9;border-right:1px solid #e2e7ec}
[data-testid="stMainBlockContainer"] {max-width:1680px;width:100%;padding:clamp(1rem,3vw,2.5rem) clamp(.8rem,3vw,2.5rem) 3rem}
[data-testid="stMetric"] {background:#ffffff;border:1px solid #e1e7ec;border-radius:14px;padding:clamp(10px,1.4vw,20px);min-width:0;height:100%;box-shadow:0 2px 8px rgba(38,55,71,.045)}
[data-testid="stMetricValue"] {color:#263747;font-size:clamp(1.1rem,2vw,1.8rem);overflow-wrap:anywhere}
[data-testid="stMetricLabel"] {color:#586b7b}
h1,h2,h3 {color:#263747;letter-spacing:-.025em;overflow-wrap:anywhere}
.hero {background:linear-gradient(115deg,#eef5f4,#ffffff 70%);border:1px solid #dce7e6;border-radius:18px;box-shadow:0 3px 12px rgba(38,55,71,.04);padding:clamp(18px,3vw,36px);margin-bottom:18px}
.hero h1 {font-size:clamp(1.55rem,3vw,2.65rem);margin:8px 0;color:#263747;line-height:1.15}
.hero p {color:#586b7b;margin:0;line-height:1.6}
.eyebrow {font-size:11px;letter-spacing:1.8px;color:#477c78;font-weight:600}
.stTabs [data-baseweb="tab-list"] {gap:6px;flex-wrap:wrap;border-bottom:1px solid #e1e7ec;padding-bottom:8px}
.stTabs [data-baseweb="tab"] {padding:10px 14px;border-radius:9px;color:#586b7b;white-space:normal}
.stTabs [aria-selected="true"] {background:#e5efee;color:#263747}
.stButton button,.stDownloadButton button {border-radius:10px;border:1px solid #dce4e9;box-shadow:none;min-height:42px;white-space:normal}
.stButton button[kind="primary"] {background:#477c78;color:#ffffff;border-color:#477c78}
.stButton button:hover,.stDownloadButton button:hover {border-color:#477c78}
[data-testid="stDataFrame"] {border:1px solid #e1e7ec;border-radius:12px;overflow:hidden;width:100%}
[data-testid="stPlotlyChart"] {border:1px solid #e1e7ec;border-radius:12px;overflow:hidden}
[data-testid="stExpander"] {border-color:#e1e7ec;border-radius:12px}
[data-testid="stCaptionContainer"] {color:#586b7b}
@media(max-width:1000px){
[data-testid="stHorizontalBlock"] {flex-wrap:wrap;gap:12px}
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {flex:1 1 220px!important;min-width:0!important;width:auto!important}
}
@media(max-width:600px){
[data-testid="stMainBlockContainer"] {padding:1rem .75rem 2rem}
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {flex:1 1 140px!important}
.stTabs [data-baseweb="tab-list"] {flex-wrap:nowrap;overflow-x:auto}
.stTabs [data-baseweb="tab"] {flex-shrink:0;padding:9px 11px;white-space:nowrap}
.hero {border-radius:12px}
.stButton button,.stDownloadButton button {width:100%}
}

.stApp {background:#fff;color:#14243b}
[data-testid="stHeader"] {background:#fff}
[data-testid="stSidebar"] {background:#f8fafc;border-right:1px solid #e2e8f0}
[data-testid="stMainBlockContainer"] {max-width:1600px;padding-top:1.6rem}
.hero {background:linear-gradient(110deg,#f0f7ff 0%,#fff 65%);border:1px solid #dbe7f5;border-left:5px solid #2563eb;padding:22px 28px;margin-bottom:8px}
.hero h1 {font-size:clamp(1.6rem,2.5vw,2.35rem);color:#14243b;margin:6px 0}
.eyebrow {color:#2563eb;letter-spacing:2px}
.hero p {color:#475569}
[data-testid="stMetric"] {border:1px solid #e2e8f0;border-top:3px solid #2563eb;box-shadow:0 3px 12px #14243b09;padding:16px 18px}
[data-testid="stMetricValue"] {font-size:1.9rem;font-weight:700;color:#14243b}
[data-testid="stMetricLabel"] {color:#475569}
[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p {color:#526176}
.stTabs [data-baseweb="tab-list"] {gap:8px;flex-wrap:wrap}
.stTabs [data-baseweb="tab"] {background:#f8fafc;border:1px solid #e2e8f0;color:#334155;padding:9px 13px;font-weight:600}
.stTabs [aria-selected="true"] {background:#eaf2ff;color:#1d4ed8;border-color:#bfdbfe}
.stButton button[kind="primary"] {background:#2563eb;border-color:#2563eb;color:white}
.stButton button:hover,.stDownloadButton button:hover {border-color:#2563eb}
.overview-kicker {font-size:11px;font-weight:700;letter-spacing:1.6px;color:#64748b;margin:8px 0}
.market-summary {display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:8px 0 18px}
.market-tile {border:1px solid #e2e8f0;border-radius:12px;padding:14px 16px;background:white;box-shadow:0 3px 10px #14243b08}
.market-tile small {display:block;color:#475569;font-size:12px}
.market-tile strong {display:block;font-size:26px;line-height:1.5;color:#14243b}
.market-tile span {font-size:11px;color:#64748b}
.market-tile.green {border-top:3px solid #16a34a}
.market-tile.amber {border-top:3px solid #d97706}
.market-tile.red {border-top:3px solid #dc2626}
.market-tile.blue {border-top:3px solid #2563eb}

.stApp {color:#111827}
h1,h2,h3,.hero h1 {color:#0f172a}
.hero p,.market-tile small,.market-tile span,.overview-kicker {color:#334155}
[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p {color:#334155!important;opacity:1}
[data-testid="stDataFrame"],[data-testid="stDataEditor"] {border:1px solid #64748b;border-radius:10px;box-shadow:0 3px 12px #0f172a0a;overflow:hidden}
[data-testid="stTable"] table {border-collapse:collapse;color:#111827}
[data-testid="stTable"] th {background:#e2e8f0;color:#0f172a;font-weight:700}
[data-testid="stTable"] td,[data-testid="stTable"] th {border:1px solid #64748b;padding:10px 12px}
[data-testid="stTable"] tbody tr:nth-child(even) {background:#f8fafc}
[data-testid="stWidgetLabel"] p {color:#111827;font-weight:600}
.stTabs [data-baseweb="tab"] {color:#1e293b;border-color:#94a3b8}
.stTabs [aria-selected="true"] {color:#1d4ed8;border-color:#2563eb}
.market-tile {border-right-color:#94a3b8;border-bottom-color:#94a3b8;border-left-color:#94a3b8}
[data-testid="stMetricLabel"] {color:#334155}

/* Refined financial workspace: strong typography, quiet surfaces. */
.stApp {font-family:Inter,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
.hero {border:1px solid #dbeafe;border-radius:20px;background:linear-gradient(120deg,#eff6ff,#fff 75%);padding:24px 30px}
.market-tile {border:1px solid #e2e8f0;border-radius:16px;box-shadow:0 4px 18px #0f172a08}
.market-tile.green {border-top:3px solid #16a34a}
.market-tile.amber {border-top:3px solid #d97706}
.market-tile.red {border-top:3px solid #dc2626}
.market-tile.blue {border-top:3px solid #2563eb}
[data-testid="stDataFrame"],[data-testid="stDataEditor"] {border:1px solid #dbe3ee;border-radius:14px;box-shadow:0 4px 20px #0f172a08;overflow:hidden}
[data-testid="stTable"] td,[data-testid="stTable"] th {border:0;border-bottom:1px solid #e2e8f0;padding:12px 16px}
[data-testid="stTable"] th {background:#f1f5f9}
.stTabs [data-baseweb="tab"] {border:1px solid transparent;background:#f8fafc;border-radius:10px}
.stTabs [aria-selected="true"] {border-color:#bfdbfe;background:#eff6ff}
[data-testid="stTextInput"] [data-baseweb="input"],[data-testid="stMultiSelect"] [data-baseweb="select"] > div {border-color:#cbd5e1;border-radius:10px;background:#fff}
[data-testid="stWidgetLabel"] p {font-size:.85rem;font-weight:600;color:#334155}
[data-testid="stVerticalBlockBorderWrapper"] {border-color:#e2e8f0;border-radius:14px}
.stButton button,.stDownloadButton button {border-color:#cbd5e1;border-radius:10px}

/* Editorial fintech typography and page rhythm */
.stApp, .stApp input, .stApp button, .stApp select {font-family: "Inter", "Segoe UI", system-ui, sans-serif}
[data-testid="stMainBlockContainer"] {max-width:1440px;padding-top:2rem}
.hero {padding:30px 34px;background:linear-gradient(115deg,#f0f6ff,#ffffff 80%);border:1px solid #dbe5f2;border-radius:22px}
.hero h1 {font-size:clamp(1.8rem,3vw,2.8rem);font-weight:750;letter-spacing:-.045em;line-height:1.15;margin:10px 0 12px}
.hero p {font-size:1rem;line-height:1.65;color:#475569}
.eyebrow {font-size:11px;font-weight:750;letter-spacing:.16em}
h2,h3 {font-weight:700;letter-spacing:-.025em;line-height:1.35}
[data-testid="stMarkdownContainer"] p {line-height:1.65}
.market-tile {padding:20px;min-height:108px}
.market-tile strong {font-size:30px;font-weight:750;letter-spacing:-.04em;font-variant-numeric:tabular-nums}
.market-tile small {font-size:13px;font-weight:600}
.market-tile span {font-size:12px;color:#475569}
.stTabs [data-baseweb="tab"] {font-size:13px;font-weight:600;padding:11px 15px}
.stButton button,.stDownloadButton button {font-weight:650;min-height:44px}
[data-testid="stWidgetLabel"] p {font-size:14px}
[data-testid="stCaptionContainer"] p {font-size:13px;line-height:1.5}
@media(max-width:600px){.hero{padding:20px}.market-tile{padding:14px;min-height:90px}}

/* Soft slate workspace */
.stApp,[data-testid="stHeader"] {background:#eef2f6;color:#172b4d}
[data-testid="stSidebar"] {background:#e5ebf3;border-color:#cbd5e1}
.hero {background:linear-gradient(115deg,#e2eaf7,#f8fafc);border-color:#cbd8e8}
.hero h1,h1,h2,h3 {color:#172b4d}
.hero p,.market-tile small,.market-tile span {color:#334155}
.market-tile,[data-testid="stMetric"] {background:#f8fafc;border-color:#d5dde7}
.market-tile.green {border-top-color:#15803d}
.market-tile.red {border-top-color:#b91c1c}
.market-tile.amber {border-top-color:#b45309}
.market-tile.blue {border-top-color:#2563eb}
.stTabs [data-baseweb="tab"] {background:#e5ebf3;color:#243b53}
.stTabs [aria-selected="true"] {background:#dbeafe;color:#1e40af}
[data-testid="stTextInput"] [data-baseweb="input"],[data-testid="stMultiSelect"] [data-baseweb="select"] > div {background:#f8fafc}
[data-testid="stDataFrame"],[data-testid="stDataEditor"] {border-color:#cbd5e1}

/* Focused workspace navigation */
[data-testid="stSidebar"] [role="radiogroup"] {gap:6px}
[data-testid="stSidebar"] [role="radiogroup"] label {padding:12px 14px;border-radius:10px;background:transparent;min-height:44px}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {background:#dbeafe;color:#1e40af;font-weight:700}
[data-testid="stSidebar"] [role="radiogroup"] label:hover {background:#dce5ef}
.section-heading {font-size:24px;font-weight:700;letter-spacing:-.035em;color:#172b4d;margin:14px 0 18px}
.hero {padding:20px 26px;margin-bottom:12px}
.hero h1 {font-size:clamp(1.5rem,2.4vw,2.2rem)}

/* Pill navigation: distinct surfaces, full-width sidebar items */
.stTabs [data-baseweb="tab-list"] {background:#dfe7f1;border:1px solid #cbd7e5;border-radius:13px;padding:6px;gap:6px;flex-wrap:wrap}
.stTabs [data-baseweb="tab"] {background:#f4f7fb;color:#334155;border:1px solid #d5deea;border-radius:9px;padding:10px 16px;min-height:42px;font-weight:600}
.stTabs [data-baseweb="tab"]:hover {background:#dbeafe;color:#1e40af}
.stTabs [data-baseweb="tab"][aria-selected="true"] {background:#244b80;color:#ffffff;border-color:#244b80;box-shadow:0 2px 5px #244b8022}
.stTabs [data-baseweb="tab"][aria-selected="true"] p {color:#ffffff}
.stTabs [data-baseweb="tab-highlight"],.stTabs [data-baseweb="tab-border"] {display:none}
[data-testid="stSidebar"] [role="radiogroup"] {width:100%;gap:8px}
[data-testid="stSidebar"] [role="radiogroup"] label {width:100%;box-sizing:border-box;background:#f2f5f9;border:1px solid #d5deea;padding:12px 14px;border-radius:10px}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {background:#244b80;border-color:#244b80;color:#ffffff}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p {color:#ffffff}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked):hover {background:#244b80}
[data-testid="stSidebar"] [role="radiogroup"] label:hover {background:#dbeafe}

/* Layered slate surfaces: clear separation without harsh grid lines */
.stApp,[data-testid="stHeader"] {background:#e3e9f0;color:#172b4d}
[data-testid="stSidebar"] {background:#d7e0eb;border-right:1px solid #b9c7d8}
.hero {background:linear-gradient(115deg,#d3dfef,#e9eff7);border:1px solid #b9c9dd}
.market-tile,[data-testid="stMetric"] {background:#f0f4f9;border:1px solid #b9c8da;box-shadow:0 3px 10px #233b5710}
.market-tile.green {border-top:3px solid #15803d}
.market-tile.red {border-top:3px solid #b91c1c}
.market-tile.amber {border-top:3px solid #b45309}
.market-tile.blue {border-top:3px solid #2563eb}
[data-testid="stDataFrame"],[data-testid="stDataEditor"] {background:#eaf0f7;border:1px solid #aebfd2;border-radius:12px;box-shadow:0 3px 12px #233b5710}
[data-testid="stExpander"],[data-testid="stVerticalBlockBorderWrapper"] {background:#edf2f8;border-color:#b9c8da;border-radius:12px}
[data-testid="stTextInput"] [data-baseweb="input"],[data-baseweb="select"] > div,[data-baseweb="base-input"] {background:#f0f4f9;border-color:#aebfd2}
[data-testid="stWidgetLabel"] p {color:#243b53;font-weight:600}
[data-testid="stCaptionContainer"] p {color:#43566e}
.stButton button,.stDownloadButton button {border-color:#aebfd2}
.stTabs [data-baseweb="tab-list"] {background:#cfdbea;border-color:#b5c5d8}
.stTabs [data-baseweb="tab"]:not([aria-selected="true"]) {background:#eaf0f7;border-color:#b9c8da}
[data-testid="stSidebar"] [class*="st-key-nav_"] {width:100%;margin:0}
[data-testid="stSidebar"] [class*="st-key-nav_"] button {width:100%;min-height:46px;border-radius:9px;justify-content:flex-start;text-align:left;padding:10px 15px;box-shadow:none;font-weight:600}
[data-testid="stSidebar"] [class*="st-key-nav_"] button p {text-align:left;font-size:14px}
[data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="secondary"] {background:#e7edf5;border:1px solid #c4d1e0;color:#243b53}
[data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="primary"] {background:#244b80;border:1px solid #244b80;color:#fff}
[data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="primary"] p {color:#fff}
[data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="secondary"]:hover {background:#d5e2f2;border-color:#aebfd2}

/* Comfortable reading scale across the workspace */
.stApp {font-size:16px}
[data-testid="stMarkdownContainer"] p {font-size:16px;line-height:1.65}
[data-testid="stSidebar"] [class*="st-key-nav_"] button {min-height:52px;padding:12px 16px}
[data-testid="stSidebar"] [class*="st-key-nav_"] button p {font-size:16px;font-weight:600;line-height:1.4}
[data-testid="stSidebar"] h3 {font-size:22px}
[data-testid="stWidgetLabel"] p {font-size:15px;font-weight:600}
[data-testid="stCaptionContainer"] p {font-size:14px;line-height:1.5}
.stTabs [data-baseweb="tab"] {font-size:15px;min-height:46px}
.stTabs [data-baseweb="tab"] p {font-size:15px;font-weight:600}
.stButton button p,.stDownloadButton button p {font-size:15px}
[data-baseweb="select"],[data-baseweb="input"] {font-size:16px}
.hero h1 {font-size:clamp(1.8rem,3vw,2.6rem)}
.hero p {font-size:16px}
.section-heading {font-size:28px}
.market-tile small {font-size:15px}
.market-tile span {font-size:14px}
.market-tile strong {font-size:32px}

/* High contrast radio controls, independent of navigation button colors */
[data-testid="stRadio"] [role="radiogroup"] label {color:#111827;font-weight:600}
[data-testid="stRadio"] [role="radiogroup"] label p {color:#111827;font-size:15px;font-weight:600}
[data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child {border:2px solid #111827!important;background:#f0f4f9!important}
[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) > div:first-child {background:#111827!important;border-color:#111827!important}
[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) > div:first-child > div {background:#ffffff!important}
[data-testid="stRadio"] input[type="radio"] {accent-color:#111827}
[data-testid="stRadio"] label:focus-within {outline:2px solid #64748b;outline-offset:3px;border-radius:4px}

/* Consistent local system typography and brand identity */
.stApp,.stApp button,.stApp input,.stApp select,.stApp textarea {font-family: "Segoe UI", Arial, sans-serif}
.stApp h1,.stApp h2,.stApp h3 {font-family:"Segoe UI",Arial,sans-serif;font-weight:700;letter-spacing:-.025em}
.brand-lockup {display:flex;align-items:center;gap:12px;padding:10px 0 22px;border-bottom:1px solid #b9c7d8;margin-bottom:14px}
.brand-symbol {width:46px;height:46px;flex:0 0 46px;border-radius:12px;background:#244b80;display:flex;align-items:center;justify-content:center}
.brand-name {font-size:19px;font-weight:700;color:#172b4d;line-height:1.3;white-space:nowrap}
.brand-subtitle {font-size:10px;font-weight:600;letter-spacing:1.25px;color:#43566e;margin-top:4px}
[data-testid="stSidebar"] [data-testid="stSidebarContent"] {padding-left:16px;padding-right:16px}
[data-testid="stSidebar"] [class*="st-key-nav_"] button {font-family:"Segoe UI",Arial,sans-serif;font-weight:600;min-height:50px;letter-spacing:0}
[data-testid="stSidebar"] [class*="st-key-nav_"] button p {font-size:15px;font-weight:600}
[data-testid="stSidebar"] [data-testid="stExpander"] summary {font-size:14px;font-weight:600}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {font-size:12px;overflow-wrap:anywhere}
</style>""",unsafe_allow_html=True)
import streamlit.components.v1 as cherry_components
btc_page_header=st.session_state.get('main_navigation','Overview')=='BTC Intelligence'
header_title="Bitcoin Intelligence" if btc_page_header else "Crypto Wealth Intelligence"
st.markdown("""<style>.cherry-page-hero{box-sizing:border-box;padding:12px 16px;margin:0;background:linear-gradient(120deg,#101a2d,#19263b);border:1px solid #475569;border-radius:16px;color:#e2e8f0}.cherry-page-hero .brandline{display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;color:#2dd4bf;font-size:12px;letter-spacing:1px}.cherry-page-hero h1{font-size:clamp(24px,3vw,30px);padding:0;margin:6px 0;color:#e2e8f0!important}.cherry-page-hero .flow{height:4px;border-radius:8px;background:linear-gradient(90deg,#38bdf8,#a78bfa,#2dd4bf,#38bdf8);background-size:200% 100%;animation:cherryHeaderFlow 3s linear infinite;margin-top:6px}@keyframes cherryHeaderFlow{to{background-position:200% 0}}@media(prefers-reduced-motion:reduce){.cherry-page-hero .flow{animation:none}}</style>""",unsafe_allow_html=True)
st.markdown(f'<div class="cherry-page-hero"><div class="brandline"><b>CHERRY CRYPTO / 2029</b><span>RESEARCH TERMINAL</span></div><h1>{header_title}</h1><div class="flow"></div></div>',unsafe_allow_html=True)
from market_alerts import render_alerts
if st.session_state.get('main_navigation','Overview')=='BTC Intelligence':
    with st.container(border=True):
        title_col, refresh_col, alerts_col=st.columns([5,2,2],vertical_alignment="center")
        title_col.caption("Auto-check: 60s · Spot research only")
        if refresh_col.button("↻ Refresh BTC",key="btc_top_refresh"):
            st.session_state["btc_toolbar_refresh"]=True
        with alerts_col:
            render_alerts()
else:
    st.caption('Spot research only • Closed-candle screening • No automatic execution')
    render_alerts()
with st.sidebar:
    st.markdown('<div class="brand-lockup"><div class="brand-symbol"><svg viewBox="0 0 32 32" width="30" height="30" fill="none" aria-hidden="true"><path d="M5 24V8M5 24H27M9 19L15 13L20 16L27 7M21 7H27V13" stroke="white" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg></div><div><div class="brand-name">Crypto Wealth</div><div class="brand-subtitle">INTELLIGENCE 2029</div></div></div>',unsafe_allow_html=True)
    valid_pages=['Overview','BTC Intelligence','Altcoin Rotation','Opportunities','My Portfolio','Research Desk']
    aliases={'Coin Opportunities':'Opportunities','Coin Research':'Altcoin Rotation','Events & Unlocks':'Research Desk','News':'Research Desk','Risk Management':'My Portfolio','Mover Reversal':'Opportunities'}
    requested=st.query_params.get('page','Overview')
    requested=aliases.get(requested,requested)
    st.session_state['main_navigation']=requested if requested in valid_pages else 'Overview'
    def navigate(dest):
        st.session_state['main_navigation']=dest
        st.query_params['page']=dest
    for destination, glyph, label in [('Overview','▦','Market Command Center'),('BTC Intelligence','₿','Bitcoin Intelligence'),('Altcoin Rotation','◎','Altcoin Rotation'),('Opportunities','↗','Opportunity Scanner'),('My Portfolio','▣','My Portfolio'),('Research Desk','⌘','Research & Learning')]:
        st.button(f'{glyph}   {label}',key='nav_'+destination,use_container_width=True,type='primary' if st.session_state['main_navigation']==destination else 'secondary',on_click=navigate,args=(destination,))
    st.divider()
    with st.expander('Data settings'):
        provider=st.selectbox('Public data provider',[AUTO,*PROVIDERS])
        if st.button('Test API connection'):
            router=Router(provider)
            for name,items in router.catalogs.items(): st.success(f'{name}: {len(items)} USDT spot pairs')
            for name,error in router.errors.items(): st.warning(f'{name}: {error}')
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
with st.sidebar:
    scan_status()
@st.cache_data(ttl=300,show_spinner=False)
def background_snapshot():
    r=requests.get('https://raw.githubusercontent.com/saicharanadepu/crypto/main/data/latest.json',timeout=10)
    r.raise_for_status()
    data=r.json()
    frame=pd.DataFrame(data['rows'])
    if not {'Pair','Signal'}.issubset(frame.columns) or frame.Pair.duplicated().any(): raise ValueError('Invalid snapshot schema')
    frame=frame.set_index('Pair').reindex(pairs).reset_index()
    missing=frame.Signal.isna()
    frame.loc[missing,'Signal']='NO DATA'
    frame.loc[missing,'Evidence']='New watchlist pair; awaiting next scan'
    stamp=pd.Timestamp(data['timestamp'])
    if stamp.tzinfo is None or stamp>pd.Timestamp.now(tz='UTC'): raise ValueError('Invalid snapshot timestamp')
    return frame,stamp.isoformat()
if st.sidebar.button('Refresh background results'):
    background_snapshot.clear()
    st.session_state.pop('result',None)
    st.session_state.pop('worker_stamp',None)
try:
    bg=background_snapshot()
except Exception as exc:
    bg=None
    st.sidebar.caption(f'Background snapshot unavailable: {exc}')
st.session_state['background_health'] = {'label':'Market scanner unavailable','color':'#f87171'}
if bg:
    age=(pd.Timestamp.now(tz='UTC')-pd.Timestamp(bg[1])).total_seconds()/3600
    from html import escape as cherry_escape
    covered=int((bg[0].Signal!="NO DATA").sum())
    coverage=100*covered/max(1,len(pairs))
    status="STALE" if age>5 or age<0 else "WITHIN FRESHNESS LIMIT"
    color="#fbbf24" if status=="STALE" else "#2dd4bf"
    if st.session_state.get('main_navigation','Overview')=='BTC Intelligence':
        st.session_state['background_health'] = {'label': f'Market scanner delayed · {age:.1f}h' if status=='STALE' else f'Market scanner fresh · {age:.1f}h', 'color': color}
    else:
        cherry_components.html(f"""<style>body{{margin:0;background:#0b1220;color:#e2e8f0;font:13px system-ui}}main{{padding:14px;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}}article{{background:#172235;border:1px solid #475569;border-radius:12px;padding:12px}}strong{{display:block;font-size:20px;margin:8px 0;color:#38bdf8}}small{{color:#cbd5e1}}.track{{height:5px;background:#334155;border-radius:5px;overflow:hidden}}.fill{{height:100%;background:#2dd4bf;animation:reveal 1s ease-out}}@keyframes reveal{{from{{opacity:.2}}}}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style><main><article><small>BACKGROUND SCANNER</small><strong style="color:{color}">{status}</strong><small>{ "Scheduled scan overdue — check workflow" if status=="STALE" else "Five-hour freshness limit" }</small></article><article><small>SNAPSHOT AGE</small><strong>{age:.1f} hours</strong><small>{cherry_escape(str(bg[1]))}</small></article><article><small>MARKET COVERAGE</small><strong>{covered}/{len(pairs)}</strong><div class="track"><div class="fill" style="width:{min(100,coverage):.2f}%"></div></div><small>{coverage:.1f}%</small></article></main>""",height=155,scrolling=True)
    if age>5 and st.session_state.get('main_navigation','Overview')!='BTC Intelligence': st.warning('Background results are stale. Check scheduled workflow status.')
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
    'Altcoin Rotation':['Coin research','Long-Term Candidates'],
    'Opportunities':['Integrated Opportunities','Opportunity Hub','Timeframe opportunities','Buy & sell zones','Intelligence lab','Mover Reversal Intelligence'],
    'My Portfolio':['Portfolio tracker','Risk calculator'],
    'Research Desk':['Technical glossary','Research queries','Data health','Token Unlock Calendar','Decision calendar','Market News','Coin News & Alerts','Technical alerts']
}
section=st.session_state.get('main_navigation','Overview')
options=sections[section]
if len(options)>1:
    page=st.selectbox('Explore '+section,options,key='subnav_'+section)
else: page=options[0]
if section=="BTC Intelligence":
    st.markdown("""<style>
    .stApp,[data-testid="stHeader"]{background:#0b1220!important;color:#e2e8f0!important}
    [data-testid="stSidebar"]{background:#101a2d!important;border-color:#334155!important;color:#e2e8f0!important}
    [data-testid="stSidebar"] :is(p,label,summary,h1,h2,h3,h4,small,span){color:#cbd5e1!important}
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="secondary"]{background:#172235!important;border:1px solid #334155!important;color:#e2e8f0!important}
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="primary"]{background:#20344e!important;border:1px solid #38bdf8!important;box-shadow:inset 3px 0 #38bdf8;color:#fff!important}
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="primary"] p{color:#7dd3fc!important}
    [data-testid="stSidebar"] [class*="st-key-nav_"] button:hover{background:#26364b!important;border-color:#a78bfa!important}
    [data-testid="stSidebar"] [data-baseweb="select"]>div{background:#172235!important;color:#e2e8f0!important;border-color:#475569!important}
    [data-testid="stSidebar"] [data-testid="stExpander"]{background:#172235!important;border-color:#475569!important}
    [data-testid="stSidebar"] button[kind="secondary"]{background:#172235!important;color:#e2e8f0!important;border-color:#475569!important}
    [data-testid="stSidebar"] button:disabled{opacity:.55!important;background:#172235!important;color:#94a3b8!important}
    [data-testid="stSidebar"] button[kind="primary"]:not([disabled]){border-color:#38bdf8!important}
    [data-testid="stSidebar"] svg{color:#94a3b8!important}
    [data-testid="stSidebar"] hr{border-color:#334155!important}
    [data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:.65rem}
    [data-testid="stSidebar"] [class*="brand"]{color:#e2e8f0!important}
    [data-testid="stMainBlockContainer"]{padding:3rem clamp(12px,1.5vw,24px) 2rem!important;max-width:1680px!important;width:100%!important;margin-inline:auto!important;box-sizing:border-box}
    [data-testid="stMain"] [data-testid="stVerticalBlock"]{gap:10px}
    [data-testid="stMain"] [data-testid="stHorizontalBlock"]{gap:10px}
    [data-testid="stMain"] [data-testid="stColumn"]{min-width:0}
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] p{font-size:15px;line-height:1.45}
    [data-testid="stMain"] [data-testid="stCaptionContainer"] p{font-size:13px;line-height:1.4;color:#d5e0ef!important}
    [data-testid="stMain"] h2{font-size:22px;letter-spacing:0;padding:4px 0}
    [data-testid="stMain"] h3{font-size:19px;letter-spacing:0;padding:4px 0}
    [data-testid="stMain"] button p,[data-testid="stMain"] summary p{font-size:15px;font-weight:600}
    [data-testid="stMain"] [data-baseweb="select"]>div{background:#172235!important;color:#f1f5f9!important;border-color:#475569!important}
    [data-testid="stMain"] [data-baseweb="select"] input{color:#f1f5f9!important}
    [data-testid="stMain"] .cherry-flow-panel{min-width:0;max-width:100%;font-family:"Segoe UI",Arial,sans-serif}
    [data-testid="stMain"] [data-testid="stAlert"]{background:#302719!important;border:1px solid #a16207;border-radius:10px}
    [data-testid="stMain"] [data-testid="stAlert"] p{color:#fde68a!important}
    [data-testid="stMain"] h1,[data-testid="stMain"] h2,[data-testid="stMain"] h3,[data-testid="stMain"] p,[data-testid="stMain"] label,[data-testid="stMain"] summary{color:#e2e8f0!important}
    [data-testid="stCaptionContainer"] p{color:#aabbd0!important}
    [data-testid="stExpander"],[data-testid="stVerticalBlockBorderWrapper"]{background:#172235!important;border-color:#334155!important}
    [data-testid="stMetric"],[data-testid="stMain"] button:not([kind="primary"]){background:#172235!important;color:#e2e8f0!important;border-color:#475569!important}
    [data-testid="stMain"] a{color:#7dd3fc!important}
    [data-testid="stRadio"] [role="radiogroup"]{gap:10px;flex-wrap:wrap}
    [data-testid="stRadio"] label{background:#172235;border:1px solid #334155;border-radius:10px;padding:8px 12px}
    [data-testid="stRadio"] label:has(input:checked){border-color:#a78bfa;background:#25304b}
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
        return {'Bullish Momentum':'color:#166534;font-weight:700','Potential Bottom':'color:#854d0e;font-weight:700','Support Breakdown':'color:#991b1b;font-weight:700'}.get(v,'')
    styled=view.style.apply(lambda row: ['background-color: #e5edf6' if i%2 else 'background-color: #f0f4f9' for i in [view.index.get_loc(row.name)]*len(row)],axis=1).map(condition_style,subset=['Market condition']).map(lambda v: {'Bullish':'color:#166534;font-weight:700','Bearish':'color:#991b1b;font-weight:700','Mixed / transition':'color:#854d0e;font-weight:700'}.get(v,''),subset=['Trend Direction']).map(lambda v:'font-weight: 600; color: #0f172a',subset=['Pair'])
    selection=st.dataframe(styled,on_select='rerun',selection_mode='single-row',key='market_coin_select',use_container_width=True,hide_index=True,row_height=44,column_config={'Pair':st.column_config.TextColumn('Asset / Pair',width='small'),'Market condition':st.column_config.TextColumn('Market condition',width='medium'),'Score':st.column_config.ProgressColumn('Technical score',min_value=0,max_value=100,format='%d')});st.download_button('Export scan',df.to_csv(index=False),'signals.csv')
    if selection.selection.rows: st.session_state['selected_market_coin']=view.iloc[selection.selection.rows[0]].Pair
    st.warning('Watch signals are technical screening only. Verify identity, liquidity, fundamentals, unlocks and risk/reward. Score is not a probability.')
if page=="Token Unlock Calendar":
    from unlocks import render
    render()
if page=="Coin research":
    from coin_detail import render as render_coin
    render_coin(pairs,provider,st.session_state.get('selected_market_coin'))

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
        @st.cache_data(ttl=300,show_spinner=False)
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
    render_news()
if page=="Decision calendar":
    st.caption('Manual verified event intake. No event is an automatic trade instruction.')
    events=st.data_editor(pd.DataFrame(columns=['Date UTC','Pair','Event','Source URL','Unlock % circulating supply','Review']),num_rows='dynamic',key='events_editor',column_config={'Review':st.column_config.SelectboxColumn(options=['Potential Buy Opportunity','Potential Sell / Risk Review','Wait for Confirmation'])})
    st.download_button('Export event calendar',events.to_csv(index=False),'events.csv')
    st.write('Technical opportunity queue (not scheduled future events)')
    st.dataframe(df[df.Signal.isin(['RALLY WATCH','REVERSAL WATCH','EXIT REVIEW'])].drop(columns=['Signal']),hide_index=True)
    st.info('Automatic unlock schedules and verified catalyst event feeds are not integrated. Verify event sources and dates. Calendar edits are session-only.')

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
        st.download_button('Export timeframe opportunities',v[cols].to_csv(index=False),'timeframe_opportunities.csv')
        st.caption('Technical candidate requires bullish trend, sweep/breakout/retest, RVOL >= 1.5 and reward/risk >= 2 at the closed price. No candidate is an automatic buy.')

if page=="Opportunity Hub":
    opportunities(df)
if page=="Long-Term Candidates":
    research()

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
