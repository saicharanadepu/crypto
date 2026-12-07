import json,re
from pathlib import Path
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
import requests

BLS="https://www.bls.gov/schedule/news_release/bls.ics"
FED="https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"

def parse_bls(raw):
    raw=re.sub(r"\r?\n[ \t]","",raw)
    out=[]
    for block in raw.split("BEGIN:VEVENT")[1:]:
        fields={}
        for line in block.splitlines():
            if ":" in line:
                k,v=line.split(":",1);fields[k.split(";")[0]]=v
        title=fields.get("SUMMARY","")
        value=fields.get("DTSTART","")
        if not title or not value: continue
        try:
            if len(value)==8:
                stamp=datetime.strptime(value,"%Y%m%d").replace(tzinfo=ZoneInfo("America/New_York"))
                precision="Date only"
            else:
                stamp=datetime.strptime(value.rstrip("Z"),"%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc if value.endswith("Z") else ZoneInfo("America/New_York"))
                precision="Scheduled time"
        except ValueError: continue
        out.append(dict(date=stamp.astimezone(timezone.utc).isoformat(),asset="Market-wide",title=title,category="Macro",source=BLS,precision=precision))
    return out

def upcoming(rows,now,days):
    from datetime import timedelta
    unique={}
    for row in rows:
        try:
            stamp=datetime.fromisoformat(row["date"].replace("Z","+00:00"))
            if stamp.tzinfo is None or not now<=stamp<=now+timedelta(days=days): continue
            if not row["source"].startswith("https://"): continue
            key=(stamp,row["asset"].upper(),row["title"].casefold())
            unique.setdefault(key,row)
        except (ValueError,KeyError,TypeError): continue
    return [unique[k] for k in sorted(unique)]

def load():
    rows=[];health=[]
    try:
        r=requests.get(BLS,timeout=10,headers={"User-Agent":"Mozilla/5.0"});r.raise_for_status()
        items=parse_bls(r.text)
        if not items: raise ValueError("Empty calendar")
        rows.extend(items);health.append("BLS: retrieved")
    except Exception as e: health.append("BLS unavailable: "+type(e).__name__)
    try:
        d=json.loads((Path(__file__).parent/"data/unlocks.json").read_text())
        for x in d.get("events",[]):
            if x.get("Unlock UTC") and x.get("Source URL") and x.get("Pair"):
                rows.append(dict(date=x["Unlock UTC"],asset=x["Pair"],title="Token unlock",category="Unlock",source=x["Source URL"],precision="Provider schedule"))
        health.append(f"Unlock snapshot: {len(d.get('events',[]))} sourced records; {d.get('timestamp')}; coverage incomplete")
    except Exception as e: health.append("Unlock snapshot unavailable: "+type(e).__name__)
    return rows,health

def render():
    import streamlit as st
    import pandas as pd
    st.subheader("Upcoming events & catalysts")
    cached=st.cache_data(ttl=900,show_spinner=False)(load)
    if st.button("Refresh upcoming events",key="event_refresh"): cached.clear()
    rows,health=cached()
    days=st.radio("Event horizon",[7,15,30,90],index=2,horizontal=True,key="event_horizon")
    result=upcoming(rows,datetime.now(timezone.utc),days)
    if result:
        d=pd.DataFrame(result)
        d["Dallas time"]=pd.to_datetime(d.date,utc=True).dt.tz_convert("America/Chicago").dt.strftime("%b %d %Y %H:%M %Z")
        st.dataframe(d[["Dallas time","asset","title","category","precision","source"]],hide_index=True,column_config={"source":st.column_config.LinkColumn("Official source")})
    else: st.warning("No verified upcoming events retrieved for this window. Coverage is incomplete.")
    with st.expander("Event source health"):
        for item in health: st.write(item)
        st.caption("FOMC, exchange listings, project catalysts and ETF deadlines are not yet automated.")
        st.markdown("[Official FOMC calendar]("+FED+")")
    st.caption("Scheduled events are not trade signals. Technical confirmation is not evaluated here.")
