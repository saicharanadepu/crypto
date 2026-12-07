import pandas as pd
import streamlit as st

def render(df,stamp=None):
    st.subheader("Altcoin rotation · market breadth")
    st.caption("Shared scanner snapshot; breadth is a participation proxy, not measured capital flow.")
    v=df.drop_duplicates("Pair").copy()
    v=v[~v.Pair.isin(["BTCUSDT","ETHUSDT"])]
    valid=v[v.Signal.ne("NO DATA")]
    a,b,c,d=st.columns(4)
    a.metric("Analyzed altcoins",len(valid))
    b.metric("Bullish momentum",int(valid.Signal.eq("RALLY WATCH").sum()))
    c.metric("Reversal watch",int(valid.Signal.eq("REVERSAL WATCH").sum()))
    d.metric("Support breakdown",int(valid.Signal.eq("EXIT REVIEW").sum()))
    if stamp: st.caption("Background snapshot UTC: "+str(stamp))
    if valid.empty:
        st.info("No usable market breadth data.")
        return
    counts=valid.Signal.value_counts().rename_axis("Condition").reset_index(name="Assets")
    counts["Share (%)"]=100*counts.Assets/len(valid)
    st.bar_chart(counts.set_index("Condition")["Share (%)"])
    if "Trend Direction" in valid:
        st.markdown("**Trend participation**")
        st.dataframe(valid["Trend Direction"].value_counts().rename_axis("Trend").reset_index(name="Assets"),hide_index=True)
    st.caption("Use Opportunity Scanner for individual setups and price levels. Relative returns versus BTC, dominance changes and sector flows require separate verified time series; no rotation regime is inferred from breadth alone.")
