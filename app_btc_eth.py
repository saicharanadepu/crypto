import streamlit as st
st.set_page_config(page_title="Cherry BTC & ETH", layout="wide")
asset = st.sidebar.radio("Asset", ["BTC", "ETH"])
from futures_context_panel import render as render_futures
render_futures(asset+"USDT")
if asset == "BTC":
    from btc_intelligence import render
    render()
else:
    from eth_intelligence import render
    render("ETH")
