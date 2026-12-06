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
    tf=st.segmented_control("Timeframe",["1h","4h","1d"],default="1h",key="alt_asset_tf") or "1h"
    strategies=[r for r in item.get("strategies",[]) if r.get("timeframe")==tf]
    active=[r for r in item.get("active",[]) if r.get("timeframe")==tf and r.get("entry") is not None]
    closed=[r for r in item.get("completed",[]) if r.get("timeframe")==tf]
    st.markdown("### "+symbol+" Reversal & Entry Intelligence")
    left,right=st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown(":green[**LONG INTELLIGENCE**]")
            st.metric("Open filled strategies",str(len(active))+" / "+str(len(strategies)) if strategies else "Unavailable")
            for p in active:
                with st.container(border=True):
                    st.markdown("**"+p["strategy"]+"**")
                    history=[r for r in closed if r["strategy"]==p["strategy"]]
                    wins=sum(r.get("outcome")=="target" for r in history)
                    st.caption(f"OPEN PAPER TRADE · Executed {len(history)+1} · Pass {wins} · Fail {len(history)-wins} · Win rate "+(f"{wins/len(history):.1%}" if history else "—"))
                    a,b,c=st.columns(3)
                    for col,label,key in [(a,"ENTRY","entry"),(b,"SL","stop"),(c,"TARGET","target")]:
                        col.metric(label,f"{p[key]:.8g}")
                    pnl=p.get("unrealized_pnl")
                    if pnl is not None:
                        st.metric("Last closed-candle net P&L",f"{pnl:+.2f} USDT")
                    st.caption("SL — ENTRY — TP · spot paper trade")
            if not active: st.caption("No confirmed filled long trades.")
    with right:
        with st.container(border=True):
            st.markdown(":red[**SHORT INTELLIGENCE**]")
            st.metric("Bearish research signals",sum(r.get("side")==-1 for r in strategies) if strategies else "Unavailable")
            st.caption("Research only · spot paper engine does not execute shorts.")
            for r in strategies:
                if r.get("side")==-1:
                    with st.container(border=True):
                        st.markdown("**"+r["strategy"]+"**")
                        st.caption(r.get("reason",""))
    for title,key in [("Strategy intelligence","strategies"),("Historical performance","backtests"),("Completed paper trades","completed")]:
        with st.expander(title):
            rows=[r for r in item.get(key,[]) if r.get("timeframe")==tf]
            if rows: st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
            else: st.caption("No recorded results")
    st.markdown("**15-day evaluation**")
    if state.get("rankings"):
        st.dataframe(pd.DataFrame(state["rankings"]), use_container_width=True, hide_index=True)
    else:
        st.caption("Rankings withheld until sufficient verified observations exist.")
