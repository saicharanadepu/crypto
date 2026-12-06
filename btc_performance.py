"""Read-only BTC report; no fabricated results or local ephemeral writes."""
import json
from pathlib import Path
import pandas as pd
import streamlit as st

FRAMES=("5M","15M","30M","1H","4H")
def render():
    st.subheader("BTC Setup Performance & Confidence")
    st.caption("Bitcoin only • Historical replay and forward paper results are kept separate.")
    mode=st.radio("Evidence",["Forward paper","Historical replay"],horizontal=True,key="btc_perf_mode")
    a,b,c=st.columns(3)
    period=a.selectbox("Report period",["All time","Today","Last 7 days","Last 30 days","Last 90 days","Custom"],key="btc_perf_period")
    zone=b.selectbox("Time zone",["America/Chicago","UTC","Asia/Kolkata"],key="btc_perf_zone")
    now=pd.Timestamp.now(tz=zone)
    c.caption("Report generated: "+now.strftime("%Y-%m-%d %H:%M:%S %Z"))
    start=end=None
    if period=="Custom":
        dates=st.date_input("Signal date range",value=(now.date()-pd.Timedelta(days=7),now.date()),key="btc_perf_dates")
        if len(dates)!=2: return
        start=pd.Timestamp(dates[0],tz=zone)
        end=pd.Timestamp(dates[1],tz=zone)+pd.DateOffset(days=1)
    elif period=="Today": start=now.normalize()
    elif period!="All time": start=now-pd.Timedelta(days=int(period.split()[1]))
    path=Path(__file__).with_name("data")/"btc_setup_outcomes.json"
    try:
        raw=json.loads(path.read_text())
        if not isinstance(raw,list): raise ValueError("Expected list")
        required={"setup_id","pair","timeframe","strategy","side","mode","filled","tp1","tp2","tp3","sl","status"}
        if any(not isinstance(x,dict) or not required.issubset(x) for x in raw): raise ValueError("Invalid outcome schema")
        rows=[x for x in raw if x["pair"] in ("BTCUSD","BTCUSDT") and x["mode"]==mode and x["timeframe"] in FRAMES]
        if len({x["setup_id"] for x in rows})!=len(rows): raise ValueError("Duplicate setup IDs")
    except FileNotFoundError:
        rows=[]
        st.info("Outcome store not connected yet. No measured performance available.")
    except (ValueError,OSError,TypeError):
        st.error("Outcome store invalid or unavailable; statistics withheld.")
        return
    def timestamp(x):
        if isinstance(x,(int,float)) and not isinstance(x,bool):
            return pd.to_datetime(x,unit="s",utc=True,errors="coerce")
        return pd.to_datetime(x,utc=True,errors="coerce")
    missing=sum(pd.isna(timestamp(x.get("signal_close"))) for x in rows)
    if missing: st.warning(f"{missing} records lack a valid signal timestamp; excluded from date-filtered reports.")
    if start is not None:
        rows=[x for x in rows if pd.notna(timestamp(x.get("signal_close"))) and timestamp(x["signal_close"])>=start and (end is None or timestamp(x["signal_close"])<end) and timestamp(x["signal_close"])<=now]
    f1,f2,f3=st.columns(3)
    target=f1.selectbox("Success target",["TP2","TP1","TP3"],key="btc_perf_target").lower()
    timeframe=f2.selectbox("Timeframe",["ALL",*FRAMES],key="btc_perf_tf")
    outcome=f3.selectbox("Trade history result",["All","Success","Failure","Pending","Expired","Ambiguous"],key="btc_perf_result")
    if timeframe!="ALL": rows=[x for x in rows if x["timeframe"]==timeframe]
    def classify(x):
        if x.get("ambiguous") or (x.get(target) and not x.get("filled")): return "Ambiguous"
        if x["filled"] and x[target]: return "Success"
        if x["filled"] and x["sl"]: return "Failure"
        if x["status"]=="EXPIRED": return "Expired"
        return "Pending"
    rows=[{**x,"Trade result":classify(x)} for x in rows]
    def pct(a,b): return f"{a/b:.1%}" if b else "—"
    def summarize(g):
        r=[x for x in g if x["filled"] and x["status"] in ("SL","TP3","EXPIRED")]
        n=len(r)
        counts={k:sum(x["Trade result"]==k for x in g) for k in ("Success","Failure","Pending","Expired","Ambiguous")}
        decided=counts["Success"]+counts["Failure"]
        return {"Setups":len(g),**counts,"Success rate":pct(counts["Success"],decided),"Failure rate":pct(counts["Failure"],decided),"Resolved":n,"Entry %":pct(sum(bool(x["filled"]) for x in g),len(g)),**{k.upper()+" %":pct(sum(bool(x[k]) for x in r),n) for k in ("tp1","tp2","tp3","sl")},"Confidence":"Unrated" if n<30 else "Validation required"}
    total=summarize(rows)
    cols=st.columns(6)
    for c,k in zip(cols,("Setups","Success","Failure","Pending","Success rate","Failure rate")): c.metric(k,total[k])
    st.caption("Success rate = success / (success + failure). Expired, pending and ambiguous excluded. Result filter affects history only.")
    st.markdown("#### Consolidated performance")
    summary=pd.DataFrame([{"Timeframe":"ALL",**total}]+[{"Timeframe":tf,**summarize([x for x in rows if x["timeframe"]==tf])} for tf in FRAMES if timeframe=="ALL" or tf==timeframe])
    st.dataframe(summary,hide_index=True,use_container_width=True)
    st.download_button("Export consolidated summary",summary.to_csv(index=False),"btc_consolidated_summary.csv")
    if rows:
        d=pd.DataFrame(rows)
        st.markdown("#### Strategy and direction breakdown")
        st.dataframe(pd.DataFrame([{"Strategy":s,"Direction":side,"Timeframe":tf,**summarize(g.to_dict("records"))} for (s,side,tf),g in d.groupby(["strategy","side","timeframe"])]),hide_index=True)
        st.markdown("#### Recorded outcomes")
        if outcome!="All": d=d[d["Trade result"]==outcome].copy()
        for k in ("signal_close","filled_at","tp1_at","tp2_at","tp3_at","sl_at","resolved_at","expires_at"):
            if k not in d: d[k]=None
            d[k]=d[k].map(lambda x: timestamp(x).tz_convert(zone).isoformat() if pd.notna(timestamp(x)) else None)
        for k in ("entry","stop","tp1_price","tp2_price","tp3_price"):
            if k not in d: d[k]=None
        d=d.sort_values("signal_close",ascending=False,na_position="last")
        first=["signal_close","timeframe","strategy","side","entry","stop","tp1_price","tp2_price","tp3_price","filled_at","tp1_at","tp2_at","tp3_at","sl_at","resolved_at","Trade result","status"]
        d=d[first+[k for k in d.columns if k not in first]]
        st.dataframe(d,hide_index=True)
        st.download_button("Export BTC outcomes",d.to_csv(index=False),"btc_outcomes.csv")
    st.caption("TP and SL rates use resolved filled setups; targets and stops may overlap. No calibrated confidence or net expectancy until validated.")
