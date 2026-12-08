import streamlit as st

st.set_page_config(page_title="CherryBTC", layout="wide", initial_sidebar_state="collapsed")
from market_alerts import render_alerts
with st.container(key="btc_compact_toolbar"):
    title, refresh, alerts = st.columns([5, 1.5, 2])
    with title:
        view = st.segmented_control("Bitcoin workspace", ["Overview", "Market & sentiment", "Cycle outlook", "Strategy lab", "Performance", "Strategy Configuration"], default="Overview", key="btc_workspace_view")
    if refresh.button("Refresh BTC"):
        st.session_state["btc_toolbar_refresh"] = True
    with alerts:
        render_alerts()
if view == "Strategy Configuration":
    from strategy_configuration import render
else:
    from btc_intelligence import render
render()
