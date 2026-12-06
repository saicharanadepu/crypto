"""V5 snapshot-first overview. No network requests or trade execution."""
import pandas as pd

def summarize(df):
    valid=df[df.Signal.isin(["WAIT","RALLY WATCH","REVERSAL WATCH","EXIT REVIEW"]) & df.Pair.notna()].drop_duplicates("Pair")
    counts=valid.Signal.value_counts()
    return {"tracked":int(df.Pair.nunique()),"covered":len(valid),"rally":int(counts.get("RALLY WATCH",0)),"reversal":int(counts.get("REVERSAL WATCH",0)),"exit":int(counts.get("EXIT REVIEW",0))}

def render(df,mode=None):
    import streamlit as st
    st.subheader("Market Command Center")
    a=summarize(df)
    cols=st.columns(4)
    for col,label,key in zip(cols,["Coverage","Rally watch","Reversal watch","Exit review"],["covered","rally","reversal","exit"]):
        col.metric(label,f"{a[key]}/{a['tracked']}" if key=="covered" else str(a[key]) if a["covered"] else "Unavailable",help="Counts from the existing scan snapshot; not probabilities or orders.")
    if not a["covered"]:
        st.warning("No usable scan snapshot. Refresh before interpreting market conditions.")
        return
    st.bar_chart(pd.Series({"Rally watch":a["rally"],"Reversal watch":a["reversal"],"Exit review":a["exit"]}))
    st.caption("Counts describe the scanned universe, not the entire crypto market. Check snapshot age above.")
    with st.expander("Understand market signals"):
        st.info("Rally watch means potential momentum; reversal watch means a possible recovery; exit review means downside risk. None is a confirmed entry.")
    st.write("**Altcoin rotation:** Not confirmed by signal counts alone. Compare BTC trend, BTC dominance, USDT dominance and altcoin relative strength in BTC Intelligence.")
    with st.expander("Detailed research counts"):
        st.json(a)
