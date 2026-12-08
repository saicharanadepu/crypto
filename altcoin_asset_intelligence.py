"""Read-only dashboard for independently collected altcoin research."""
import json
from pathlib import Path
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
def universe():
    return sorted(set((ROOT / "pairs.txt").read_text().split()) | {"ETHUSDT","SOLUSDT","LINKUSDT","AAVEUSDT"})

def render():
    from engine import BASES, markets
    from futures_context_panel import render as render_futures
    @st.cache_data(ttl=300,max_entries=1,show_spinner=False)
    def active_contracts():
        return markets(next(iter(BASES.values())))
    try:
        supported=sorted(active_contracts()-{"BTCUSDT","ETHUSDT","ZECUSDT","XAUUSDT","XAUTUSDT"})
    except Exception:
        st.warning("Futures contract catalog unavailable; no spot fallback.")
        return
    if not supported:
        st.info("No active altcoin futures contracts available.")
        return
    selected=st.selectbox("Select futures contract",supported,key="altcoin_futures_contract")
    render_futures(selected)
    from btc_reversal import render as render_reversal
    render_reversal(None,asset=selected)
    st.divider()
    st.caption("Archived research below is not verified as futures-only.")
    st.subheader("Altcoin Asset Intelligence")
    st.caption("Independent closed-candle research • paper trading only")
    path = ROOT / "data" / "altcoin_intelligence.json"
    state = json.loads(path.read_text()) if path.exists() else {}
    assets = state.get("assets", {})
    eligible = sorted(s for s in universe() if any(isinstance(r,dict) and r.get("candle") and r.get("source") for r in assets.get(s,{}).get("strategies",[])))
    a,b,c = st.columns(3)
    a.metric("Configured pairs", len(universe()))
    b.metric("Pairs with research", len(eligible))
    c.metric("Evaluation start", state.get("started_at") or "Not started")
    with st.expander("Potential breakout opportunities",expanded=True):
        selected_frames=st.multiselect('Breakout timeframes',['15m','30m','1h','4h','1d'],default=['15m','30m','1h','4h','1d'],key='alt_breakout_frames')
        opportunities=[]
        for s in eligible:
            for r in assets[s].get("strategies",[]):
                if r.get("timeframe") in selected_frames and r.get("side")==1 and r.get("strategy") in ("Trendline","Triangle compression"):
                    opportunities.append(dict(Coin=s,Timeframe=r.get("timeframe"),Strategy=r.get("strategy"),Evidence=r.get("reason"),Entry=r.get("entry"),SL=r.get("stop"),Target=r.get("target"),Candle=pd.to_datetime(r["candle"],unit="s",utc=True)))
        if opportunities:
            st.dataframe(pd.DataFrame(opportunities),hide_index=True,use_container_width=True)
        else:
            st.caption("No recorded bullish breakout candidates.")
        st.caption("Latest collected research candidates; not live confirmed entries or guaranteed rallies.")
    if not eligible:
        st.info("No verified analyzed coins yet. The selector will appear after the background research publishes valid results.")
        return
    if st.session_state.get("altcoin_intelligence_symbol") not in eligible:
        st.session_state["altcoin_intelligence_symbol"]=eligible[0]
    symbol = st.selectbox("Select analyzed altcoin", eligible, key="altcoin_intelligence_symbol")
    item = assets.get(symbol, {})
    st.caption("Snapshot: " + str(item.get("updated_at", "Not collected")))
    if item.get("error"):
        st.warning(item["error"])
    if not item.get("strategies"):
        st.info("No verified research for this asset yet.")
    with st.expander("Legacy spot research and historical performance"):
        for title,key in [("Strategy intelligence","strategies"),("Historical performance","backtests"),("Completed spot paper trades","completed")]:
            st.markdown("**"+title+"**")
            rows=item.get(key,[])
            if rows: st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
            else: st.caption("No recorded results")
    st.markdown("**15-day evaluation**")
    if state.get("rankings"):
        st.dataframe(pd.DataFrame(state["rankings"]), use_container_width=True, hide_index=True)
    else:
        st.caption("Rankings withheld until sufficient verified observations exist.")
