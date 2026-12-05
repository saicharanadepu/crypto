import json,time
from pathlib import Path
from datetime import datetime
import streamlit as st

def render():
    st.subheader("BTC Live Intelligence V6 — Institutional Swing Intelligence")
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
        if t.get("status")=="ok" and t["data"].get("model")=="swing_v52":
            v=t["data"]; a,b,c=st.columns(3)
            a.metric("BTC live price",f"${v['live_price']:,.2f}")
            b.metric("Support",f"${v['support']:,.2f}",help="Lowest low of prior 20 completed four-hour candles.")
            c.metric("Resistance",f"${v['resistance']:,.2f}",help="Highest high of prior 20 completed four-hour candles.")
            from institutional_v6 import assess
            decision=assess(w)
            st.write("**"+decision["state"]+"**")
            st.caption(decision["reason"])
            if decision.get("missing"): st.warning("Missing evidence: "+", ".join(decision["missing"]))
            st.table([{"Timeframe":k,"Trend":f["trend"],"Support":f["support"],"Resistance":f["resistance"]} for k,f in v["frames"].items()])
            st.write("Swing watch requires daily, 4H and 1H trend alignment using 20/50-period averages. Not a confirmed entry; retest and cross-market confirmation remain separate.")
            if d.get("new_alert"): st.info("New swing alignment state in latest scan.")
        else: st.warning("Technical scenario unavailable.")
        st.caption("BTC dominance falling alone does not confirm altcoin rotation. Historical dominance and altcoin breadth are required.")
        for name,r in w.items():
            with st.expander(name.title()+" — "+r["status"]):
                st.json(r.get("data",r.get("error","Source stale")))
        st.caption("News not configured. No calibrated probabilities or trade execution.")
    except (ValueError,KeyError,TypeError) as e: st.warning("Invalid research snapshot: "+str(e))
