import json,time
from pathlib import Path
from datetime import datetime
import streamlit as st

def render():
    st.subheader("BTC Live Intelligence V5.1")
    p=Path("data/btc_live.json")
    if not p.exists(): st.info("Awaiting first background scan.");return
    try:
        d=json.loads(p.read_text()); age=time.time()-datetime.fromisoformat(d["generated_at"]).timestamp()
        st.caption("Last scan: "+d["generated_at"])
        if not 0<=age<=900: st.warning("Snapshot stale; scenarios suppressed.");return
        w=d["workers"]
        for name,r in w.items():
            if r["status"]=="ok":
                v=r["data"]; stamp=v.get("source_time",v.get("candle_end",0))
                if not -60<=time.time()-stamp<=r["max_age"]: w[name]={"status":"stale"}
        t=w.get("technical",{})
        if t.get("status")=="ok":
            v=t["data"]; a,b,c=st.columns(3)
            a.metric("BTC closed price",f"${v['close']:,.2f}")
            b.metric("Support",f"${v['support']:,.2f}",help="Lowest low of prior 30 completed five-minute candles.")
            c.metric("Resistance",f"${v['resistance']:,.2f}",help="Highest high of prior 30 completed five-minute candles.")
            st.write("**"+d["scenario"]+"**")
            st.write("Bullish: close above resistance; bearish: close below support; otherwise range. Retest and higher timeframe confirmation required.")
            if d.get("new_alert"): st.info("New breakout/breakdown state in latest scan.")
        else: st.warning("Technical scenario unavailable.")
        st.caption("BTC dominance falling alone does not confirm altcoin rotation. Historical dominance and altcoin breadth are required.")
        for name,r in w.items():
            with st.expander(name.title()+" — "+r["status"]):
                st.json(r.get("data",r.get("error","Source stale")))
        st.caption("News not configured. No calibrated probabilities or trade execution.")
    except (ValueError,KeyError,TypeError) as e: st.warning("Invalid research snapshot: "+str(e))
