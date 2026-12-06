"""Run with streamlit run liquidity_lab.py. Local CSV only."""
import pandas as pd
import streamlit as st
from liquidity_offline import scan_offline,render_offline
from liquidity_replay import replay,performance

st.title("Liquidity Intelligence — Offline Lab")
st.caption("No exchange connections. No production ledger changes.")
upload=st.file_uploader("Historical OHLCV CSV",type="csv")
tf=st.selectbox("Timeframe",["1M","5M","15M","30M","1H","4H","6H","12H","1D","1W"],index=4)
step=dict(zip(["1M","5M","15M","30M","1H","4H","6H","12H","1D","1W"],[60,300,900,1800,3600,14400,21600,43200,86400,604800]))[tf]
if upload is not None:
    try:
        d=pd.read_csv(upload)
        cols=["timestamp","open","high","low","close","volume"]
        d=d[cols].apply(pd.to_numeric,errors="raise").sort_values("timestamp").reset_index(drop=True)
        if d.isna().any().any() or d.timestamp.duplicated().any() or (d.timestamp.diff().dropna()!=step).any():
            raise ValueError("Missing, duplicate or non-contiguous bars")
        if len(d)<100: raise ValueError("At least 100 bars required")
        if st.button("Run offline replay"):
            rows=[]
            for i in range(99,len(d)):
                rows.extend(scan_offline(d.iloc[max(0,i-499):i+1],step=step,signal_close=int(d.timestamp.iloc[i])+step))
            st.session_state["liquidity_lab_result"]=(rows,replay(d,rows,step))
        if "liquidity_lab_result" in st.session_state:
            rows,trades=st.session_state["liquidity_lab_result"]
            render_offline(rows)
            st.subheader("Independent historical performance")
            st.dataframe(performance(trades),use_container_width=True)
            st.dataframe(pd.DataFrame(trades),use_container_width=True)
    except (ValueError,KeyError) as e:
        st.error(str(e))
