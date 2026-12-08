import streamlit as st

st.set_page_config(page_title="CherryGold", layout="wide", initial_sidebar_state="collapsed")

from eth_intelligence import render

render("XAU")
