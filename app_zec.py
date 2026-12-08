import streamlit as st

st.set_page_config(page_title="CherryZEC", layout="wide", initial_sidebar_state="collapsed")

from eth_intelligence import render

render("ZEC")
