import streamlit as st
st.set_page_config(page_title="Cherry BTC & ETH", layout="wide")
asset = st.sidebar.radio("Asset", ["BTC", "ETH"])
if asset == "BTC":
    from btc_intelligence import render
    render()
else:
    from eth_intelligence import render
    render("ETH")
