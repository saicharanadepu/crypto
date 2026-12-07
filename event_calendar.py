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
            if stamp.tzinfo is None: continue
            if row.get("precision","").startswith("Date only"):
                if not now.astimezone(ZoneInfo("America/New_York")).date()<=stamp.astimezone(ZoneInfo("America/New_York")).date()<=(now+timedelta(days=days)).astimezone(ZoneInfo("America/New_York")).date(): continue
            elif not now<=stamp<=now+timedelta(days=days): continue
            if not row["source"].startswith("https://"): continue
            key=(stamp,row["asset"].upper(),row["title"].casefold())
            unique.setdefault(key,row)
        except (ValueError,KeyError,TypeError): continue
    return [unique[k] for k in sorted(unique)]

def parse_fed(raw):
    from html import unescape
    from datetime import timedelta
    plain=unescape(re.sub(r"<[^>]+>"," ",raw))
    plain=re.sub(r"\s+"," ",plain)
    out=[]
    parts=re.split(r"(\d{4}) FOMC Meetings",plain)
    months="January February March April May June July August September October November December".split()
    for year,body in zip(parts[1::2],parts[2::2]):
        for m in re.finditer(r"\b("+"|".join(months)+r")(?:/("+ "|".join(months)+r"))?\s+(\d{1,2})\s*[-–]\s*(\d{1,2})\b",body):
            try:
                date=datetime(int(year),months.index(m[2] or m[1])+1,int(m[4]),tzinfo=ZoneInfo("America/New_York"))
            except ValueError: continue
            out.append(dict(date=date.astimezone(timezone.utc).isoformat(),asset="Market-wide",title="FOMC decision day",category="Macro",source=FED,precision="Date only; schedule subject to confirmation"))
    return out

def public_unlocks(feed):
    out=[]
    for e in feed.get("events",[]):
        if not isinstance(e,dict) or not all(e.get(k) for k in ("sym","slug","date")): continue
        docs=(e.get("verify") or {}).get("docs") or {}
        if e.get("date_unconfirmed") or e.get("data_check") or docs.get("match") in ("date_differs","amount_differs"): continue
        try:
            stamp=datetime.fromisoformat(e["date"].replace("Z","+00:00"))
            if stamp.tzinfo is None: continue
        except (ValueError,TypeError): continue
        out.append(dict(date=stamp.isoformat(),asset=e["sym"].upper(),title="Token unlock",category="Unlock",source="https://billibo6.github.io/unlockpulse/data.json",precision="Third-party schedule; identity not independently verified"))
    return out

def load():
    rows=[];health=[]
    try:
        r=requests.get("https://billibo6.github.io/unlockpulse/data.json",timeout=15);r.raise_for_status()
        items=public_unlocks(r.json());rows.extend(items)
        health.append(f"Unlock Pulse: {len(items)} provider-reported records; partial coverage")
    except Exception as e:
        health.append("Unlock Pulse unavailable: "+type(e).__name__)
        try:
            archive=json.loads((Path(__file__).parent/"data/unlock_history.json").read_text())
            items=public_unlocks({"events":[x for x in archive.get("records",[]) if x.get("verification_status") in ("Provider reported","Provider document match")]})
            for x in items: x["precision"]="Archived third-party schedule; may be stale"
            rows.extend(items)
            health.append(f"Unlock archive fallback: {len(items)} records; {archive.get('timestamp')}")
        except Exception as exc: health.append("Unlock archive unavailable: "+type(exc).__name__)
    try:
        r=requests.get(FED,timeout=10);r.raise_for_status()
        items=parse_fed(r.text)
        if not items: raise ValueError("Empty FOMC calendar")
        rows.extend(items);health.append("Federal Reserve: retrieved")
    except Exception as e: health.append("Federal Reserve unavailable: "+type(e).__name__)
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
    pairs=set((Path(__file__).parent/"pairs.txt").read_text().upper().split())
    covered={x["asset"].upper() if x["asset"].upper().endswith("USDT") else x["asset"].upper()+"USDT" for x in result if x["category"]=="Unlock"} & pairs
    st.caption(f"Upcoming unlock ticker coverage: {len(covered)}/{len(pairs)} tracked pairs; provisional identity matches only. Other pairs have unknown coverage.")
    if result:
        d=pd.DataFrame(result)
        d["Dallas time"]=pd.to_datetime(d.date,utc=True).dt.tz_convert("America/Chicago").dt.strftime("%b %d %Y %H:%M %Z")
        date_only=d.precision.str.startswith("Date only")
        d.loc[date_only,"Dallas time"]=pd.to_datetime(d.loc[date_only,"date"],utc=True).dt.tz_convert("America/New_York").dt.strftime("%b %d %Y")+" · time TBD"
        st.dataframe(d[["Dallas time","asset","title","category","precision","source"]],hide_index=True,column_config={"source":st.column_config.LinkColumn("Source")})
    else: st.warning("No verified upcoming events retrieved for this window. Coverage is incomplete.")
    with st.expander("Event source health"):
        for item in health: st.write(item)
        st.caption("Exchange listings, project catalysts and ETF deadlines are not yet automated.")
        st.markdown("[Official FOMC calendar]("+FED+")")
    st.caption("Scheduled events are not trade signals. Technical confirmation is not evaluated here.")
