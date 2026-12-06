"""Read-only dashboard for independently collected altcoin research."""
import json
from pathlib import Path
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
def universe():
    return sorted(set((ROOT / "pairs.txt").read_text().split()) | {"ETHUSDT","SOLUSDT","LINKUSDT","AAVEUSDT"})

def render():
    st.subheader("Altcoin Asset Intelligence")
    st.caption("Independent closed-candle research • paper trading only")
    path = ROOT / "data" / "altcoin_intelligence.json"
    state = json.loads(path.read_text()) if path.exists() else {}
    assets = state.get("assets", {})
    a,b,c = st.columns(3)
    a.metric("Configured pairs", len(universe()))
    b.metric("Pairs with research", sum(bool(v.get("strategies")) for v in assets.values()))
    c.metric("Evaluation start", state.get("started_at") or "Not started")
    symbol = st.selectbox("Select altcoin", universe(), key="altcoin_intelligence_symbol")
    item = assets.get(symbol, {})
    st.caption("Snapshot: " + str(item.get("updated_at", "Not collected")))
    if item.get("error"):
        st.warning(item["error"])
    if not item.get("strategies"):
        st.info("No verified research for this asset yet.")
    from btc_reversal import render as render_reversal
    render_reversal(None,asset=symbol)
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
