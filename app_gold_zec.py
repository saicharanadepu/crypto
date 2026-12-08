import streamlit as st
st.set_page_config(page_title="Cherry Gold & Zcash", layout="wide")
asset = st.sidebar.radio("Asset", ["Gold", "ZEC"])
if asset == "ZEC":
    from eth_intelligence import render
    render("ZEC")
else:
    st.info("Gold intelligence requires a validated XAUUSD market data provider and session-aware candle processing before paper trading can be enabled.")
