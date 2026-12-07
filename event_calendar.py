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

SEC_RULES="https://www.sec.gov/rules-regulations/self-regulatory-organization-rulemaking"
FR_API="https://www.federalregister.gov/api/v1/documents.json"

def regulatory_events(feed):
    out=[]
    for doc in feed.get("results",[]):
        title=str(doc.get("title") or "")
        abstract=str(doc.get("abstract") or "")
        combined=title+" "+abstract
        if not re.search(r"\b(bitcoin|ether|ethereum|crypto(?:currency|asset|[- ]asset)?|digital assets?|solana|xrp|dogecoin|litecoin)\b",combined,re.I): continue
        url=doc.get("html_url") or ""
        if not url.startswith("https://www.federalregister.gov/"): continue
        etf=bool(re.search(r"exchange.traded|\bETF\b|commodity.based trust",combined,re.I))
        for field,label in (("comments_close_on","Public comment deadline"),("effective_on","Rule effective date")):
            try: stamp=datetime.strptime(doc.get(field) or "","%Y-%m-%d").replace(tzinfo=ZoneInfo("America/New_York"))
            except (ValueError,TypeError): continue
            out.append(dict(date=stamp.astimezone(timezone.utc).isoformat(),asset="Market-wide",title=label+": "+title,category="ETF regulatory" if etf else "Regulatory",source=url,precision="Date only; not an approval forecast"))
    return out

def etf_decision_dates(raw,title,url):
    from html import unescape
    if not url.startswith("https://www.federalregister.gov/"): return []
    plain=unescape(re.sub(r"<[^>]+>"," ",raw))
    plain=re.sub(r"\s+"," ",plain)
    if not re.search(r"\b(bitcoin|ethereum|ether|solana|xrp|crypto|digital asset)\b",title+" "+plain,re.I): return []
    if not re.search(r"exchange.traded|\bETF\b|commodity.based trust",title+" "+plain,re.I): return []
    out=[]
    for m in re.finditer(r"designates\s+([A-Z][a-z]+\s+\d{1,2},\s+\d{4})\s+as the date by which the Commission should\s+(approve or disapprove(?:\s+the proposed rule change)?(?:,?\s+or institute proceedings[^.;]{0,180})?)",plain,re.I):
        try: stamp=datetime.strptime(m[1],"%B %d, %Y").replace(tzinfo=ZoneInfo("America/New_York"))
        except ValueError: continue
        label="ETF decision or proceedings deadline" if "institute proceedings" in m[2].lower() else "ETF approve/disapprove deadline"
        out.append(dict(date=stamp.astimezone(timezone.utc).isoformat(),asset="Market-wide",title=label+": "+title,category="ETF regulatory",source=url,precision="Date only; SEC designation, not predicted outcome"))
    return out

def regulatory_hearings(feed):
    out=[]
    for doc in feed.get("results",[]):
        title=doc.get("title") or ""
        abstract=doc.get("abstract") or ""
        url=doc.get("html_url") or ""
        if not url.startswith("https://www.federalregister.gov/"): continue
        if not re.search(r"\b(crypto(?:currency|assets?)?|bitcoin|ethereum|digital assets?)\b",title+" "+abstract,re.I): continue
        for m in re.finditer(r"(?:hearing|public meeting|roundtable)\s+(?:will be held|is scheduled|will take place)\s+on\s+([A-Z][a-z]+\s+\d{1,2},\s+\d{4})",abstract,re.I):
            try: stamp=datetime.strptime(m[1],"%B %d, %Y").replace(tzinfo=ZoneInfo("America/New_York"))
            except ValueError: continue
            out.append(dict(date=stamp.astimezone(timezone.utc).isoformat(),asset="Market-wide",title="Regulatory hearing or meeting: "+title,category="Regulatory hearing",source=url,precision="Date only; official notice, subject to change"))
    return out

def fetch_regulatory():
    from datetime import timedelta
    rows=[]
    for agency in ("securities-and-exchange-commission","commodity-futures-trading-commission"):
        params={"conditions[agencies][]":agency,"conditions[publication_date][gte]":(datetime.now(timezone.utc)-timedelta(days=180)).date().isoformat(),"per_page":100,"order":"newest","conditions[term]":"crypto OR bitcoin OR ethereum OR digital assets"}
        for field in ("title","abstract","html_url","comments_close_on","effective_on","raw_text_url"):
            params.setdefault("fields[]",[]).append(field)
        r=requests.get(FR_API,params=params,timeout=20);r.raise_for_status()
        data=r.json()
        if not isinstance(data.get("results"),list): raise ValueError("Unexpected Federal Register schema")
        rows.extend(regulatory_events(data))
        rows.extend(regulatory_hearings(data))
        if agency=="securities-and-exchange-commission":
            for doc in data["results"]:
                title=doc.get("title") or ""
                url=doc.get("raw_text_url") or ""
                if not re.search(r"longer period|designation|extension",title,re.I): continue
                if not url.startswith("https://www.federalregister.gov/"): continue
                try:
                    body=requests.get(url,timeout=8);body.raise_for_status()
                    rows.extend(etf_decision_dates(body.text,title,doc.get("html_url") or ""))
                except requests.RequestException: continue
    return rows

def confirmed_launches():
    # Curated primary-source evidence, not an automated discovery feed.
    records=[
        ("2024-01-11","BTC","BITB","https://www.nyse.com/publicdocs/nyse/markets/nyse/rule-interpretations/2024/NYSE_RB-24-010.pdf"),
        ("2024-01-11","BTC","EZBC","https://cdn.cboe.com/resources/regulation/circulars/products/IC-2024-011.pdf"),
        ("2025-09-19","Multi-asset","GDLC","https://www.sec.gov/Archives/edgar/data/1729997/000119312525208899/gdlc_press_release_9.19.htm"),
        ("2026-07-16","Multi-asset","TKNZ","https://investors.troweprice.com/news-releases/news-release-details/t-rowe-price-debuts-industrys-first-actively-managed-multi-token"),
    ]
    return [dict(date=datetime.fromisoformat(day).replace(tzinfo=ZoneInfo("America/New_York")).astimezone(timezone.utc).isoformat(),asset=asset,title="Confirmed ETF trading launch: "+ticker,category="ETF launch",source=url,precision="Date only; primary-source announcement") for day,asset,ticker,url in records]

def launch_announcements(raw,source):
    from html import unescape
    from urllib.parse import urlparse
    host=urlparse(source).hostname
    if host not in ("www.sec.gov","sec.gov"): return []
    plain=re.sub(r"\s+"," ",unescape(re.sub(r"<[^>]+>"," ",raw)))
    if not re.search(r"\b(bitcoin|ethereum|ether|solana|xrp|crypto|digital assets?)\b",plain,re.I): return []
    if not re.search(r"\bETF\b|exchange.traded fund",plain,re.I): return []
    out=[]
    for m in re.finditer(r"([^.!?]{0,160}\b(?:will begin trading|will commence trading|is scheduled to begin trading)\s+(?:on\s+)?(?:[A-Za-z]+,\s+)?([A-Z][a-z]+\s+\d{1,2},\s+\d{4}))",plain,re.I):
        sentence=m[1].strip()
        if re.search(r"subject to|pending|if approved|expects|anticipates|not |may ",sentence,re.I): continue
        try: stamp=datetime.strptime(m[2],"%B %d, %Y").replace(tzinfo=ZoneInfo("America/New_York"))
        except ValueError: continue
        out.append(dict(date=stamp.astimezone(timezone.utc).isoformat(),asset="Market-wide",title="Announced ETF launch: "+sentence,category="ETF launch",source=source,precision="Date only; issuer announcement, subject to later changes"))
    return out

def discover_launches():
    from datetime import timedelta
    from urllib.parse import quote
    end=datetime.now(timezone.utc).date()
    headers={"User-Agent":"Crypto calendar research contact research@example.com","Accept":"application/json"}
    r=requests.get("https://efts.sec.gov/LATEST/search-index",params={"q":'"will begin trading" AND (bitcoin OR ethereum OR crypto OR solana OR XRP)',"dateRange":"custom","startdt":str(end-timedelta(days=30)),"enddt":str(end),"forms":"8-K,6-K,EX-99.1"},headers=headers,timeout=12)
    r.raise_for_status()
    hits=r.json()["hits"]["hits"]
    rows=[]
    for hit in hits[:12]:
        src=hit.get("_source",{})
        ident=hit.get("_id","").split(":")
        ciks=src.get("ciks") or []
        if len(ident)!=2 or not ciks or not re.fullmatch(r"[0-9-]+",ident[0]) or not re.fullmatch(r"[A-Za-z0-9_.-]+",ident[1]): continue
        url="https://www.sec.gov/Archives/edgar/data/"+str(int(ciks[0]))+"/"+ident[0].replace("-","")+"/"+quote(ident[1])
        try:
            doc=requests.get(url,headers=headers,timeout=8);doc.raise_for_status()
            rows.extend(launch_announcements(doc.text,url))
        except requests.RequestException: continue
    return rows

NASDAQ_RSS="https://www.nasdaqtrader.com/rss.aspx?feed=currentheadlines&categorylist=0"

def nasdaq_listing_events(raw):
    import xml.etree.ElementTree as ET
    from urllib.parse import urlparse
    rows=[]
    for item in ET.fromstring(raw).findall(".//item"):
        title=item.findtext("title") or ""
        url=item.findtext("link") or ""
        if urlparse(url).hostname not in ("www.nasdaqtrader.com","nasdaqtrader.com"): continue
        if not re.search(r"\b(bitcoin|ethereum|ether|solana|xrp|crypto|digital assets?)\b",title,re.I): continue
        if not re.search(r"\bETF\b|\bETP\b",title,re.I): continue
        m=re.search(r"Nasdaq to Begin Listing .+? on (?:[A-Za-z]+,\s+)?([A-Z][a-z]+\s+\d{1,2},\s+\d{4})",title,re.I)
        if not m: continue
        try: stamp=datetime.strptime(m[1],"%B %d, %Y").replace(tzinfo=ZoneInfo("America/New_York"))
        except ValueError: continue
        rows.append(dict(date=stamp.astimezone(timezone.utc).isoformat(),asset="Market-wide",title=title,category="ETF launch",source=url,precision="Date only; Nasdaq scheduled listing, subject to change"))
    return rows

def cboe_links(raw,base,now):
    from html.parser import HTMLParser
    from urllib.parse import urljoin,urlparse,parse_qs
    from datetime import timedelta
    links=set()
    class Parser(HTMLParser):
        def handle_starttag(self,tag,attrs):
            if tag!="a": return
            url=urljoin(base,dict(attrs).get("href",""))
            p=urlparse(url);q=parse_qs(p.query)
            if p.scheme!="https" or p.hostname!="www.cboe.com" or p.path.rstrip("/")!="/us/equities/notices/new_listings/details": return
            if q.get("etf")!=["true"] or q.get("ipo")!=["true"]: return
            try: day=datetime.fromisoformat(q["first_trade_dt"][0]).date()
            except (KeyError,ValueError,IndexError): return
            if now.date()-timedelta(days=2)<=day<=now.date()+timedelta(days=90): links.add(url)
    Parser().feed(raw)
    return sorted(links)

def cboe_listing_events(raw,url):
    from html.parser import HTMLParser
    from urllib.parse import urlparse,parse_qs
    p=urlparse(url)
    if p.scheme!="https" or p.hostname!="www.cboe.com" or p.path.rstrip("/")!="/us/equities/notices/new_listings/details": return []
    q=parse_qs(p.query)
    if q.get("ipo")!=["true"] or q.get("etf")!=["true"]: return []
    try: day=datetime.fromisoformat(q["first_trade_dt"][0]).date()
    except (KeyError,ValueError,IndexError): return []
    class Parser(HTMLParser):
        def __init__(self): super().__init__();self.rows=[];self.row=None;self.cell=None
        def handle_starttag(self,tag,attrs):
            if tag=="tr": self.row=[]
            elif tag=="td" and self.row is not None: self.cell=[]
        def handle_data(self,data):
            if self.cell is not None: self.cell.append(data)
        def handle_endtag(self,tag):
            if tag=="td" and self.cell is not None: self.row.append(" ".join(self.cell).strip());self.cell=None
            elif tag=="tr" and self.row is not None: self.rows.append(self.row);self.row=None
    parser=Parser();parser.feed(raw);out=[]
    for row in parser.rows:
        if len(row)<3: continue
        ticker,name,date=row[:3]
        if ticker not in q.get("symbols",[""])[0].split(","): continue
        if not re.search(r"\b(bitcoin|ethereum|ether|solana|xrp|crypto|digital assets?|dogecoin|litecoin|tron)\b",name,re.I): continue
        try: actual=datetime.strptime(date.split(", ",1)[-1],"%B %d, %Y").date()
        except ValueError: continue
        if actual!=day: continue
        stamp=datetime.combine(day,datetime.min.time(),tzinfo=ZoneInfo("America/New_York"))
        out.append(dict(date=stamp.astimezone(timezone.utc).isoformat(),asset="Market-wide",title=f"Cboe scheduled ETF launch: {ticker} — {name}",category="ETF launch",source=url,precision="Date only; exchange first trading date, subject to change"))
    return out

def discover_cboe():
    now=datetime.now(timezone.utc);rows=[];links=set()
    for year in {now.year,(now.year+1)} if now.month>=10 else {now.year}:
        base=f"https://www.cboe.com/us/equities/notices/new_listings/{year}/"
        r=requests.get(base,timeout=10);r.raise_for_status()
        links.update(cboe_links(r.text,base,now))
    for url in sorted(links)[:20]:
        r=requests.get(url,timeout=8);r.raise_for_status()
        rows.extend(cboe_listing_events(r.text,url))
    return rows,len(links)

def classify_event_assets(row):
    result=dict(row)
    if row.get("category") not in ("ETF launch","ETF regulatory","Regulatory","Regulatory hearing"): return result
    title=row.get("title","")
    aliases={"BTC":r"bitcoin|BTC","ETH":r"ethereum|ether|ETH","SOL":r"solana|SOL","XRP":r"XRP","DOGE":r"dogecoin|DOGE","LTC":r"litecoin|LTC","ADA":r"cardano|ADA","AVAX":r"avalanche|AVAX","DOT":r"polkadot|DOT","LINK":r"chainlink|LINK","HBAR":r"hedera|HBAR","TRX":r"tron|TRX","BNB":r"BNB","SUI":r"SUI"}
    assets=[ticker for ticker,pattern in aliases.items() if re.search(r"(?<!\w)(?:"+pattern+r")(?!\w)",title,re.I)]
    if assets and row.get("asset")=="Market-wide":
        result["asset"]=", ".join(assets)
        result["relevance"]="Explicit asset mention; exposure not independently verified"
    else:
        result["relevance"]="Market-wide or underlying exposure unspecified" if row.get("asset")=="Market-wide" else "Curated asset classification"
    result["impact_direction"]="Unknown until outcome and market response"
    return result

def load():
    rows=confirmed_launches();health=["ETF launches: curated primary-source historical records; historical records; bounded SEC discovery below"]
    try:
        items,count=discover_cboe();rows.extend(items)
        health.append(f"Cboe: {len(items)} crypto launches from {min(count,20)}/{count} eligible detail links; zero links may indicate dynamic page or no notices")
    except Exception as e: health.append("Cboe unavailable: "+type(e).__name__)
    try:
        r=requests.get(NASDAQ_RSS,timeout=10);r.raise_for_status()
        items=nasdaq_listing_events(r.text);rows.extend(items)
        health.append(f"Nasdaq listing alerts: {len(items)} explicit crypto ETF dates; title-based coverage")
    except Exception as e: health.append("Nasdaq listing alerts unavailable: "+type(e).__name__)
    try:
        items=discover_launches();rows.extend(items)
        health.append(f"SEC issuer launch search: {len(items)} explicit announcement records; bounded coverage")
    except Exception as e: health.append("SEC launch discovery unavailable: "+type(e).__name__)
    try:
        items=fetch_regulatory();rows.extend(items)
        health.append(f"Federal Register SEC/CFTC: {len(items)} dated regulatory records; bounded search, not exhaustive")
    except Exception as e: health.append("Federal Register unavailable: "+type(e).__name__)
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
    return [classify_event_assets(row) for row in rows],health

def read_snapshot(path=None,now=None):
    from datetime import timedelta
    path=Path(path) if path else Path(__file__).parent/"data/event_calendar.json"
    now=now or datetime.now(timezone.utc)
    data=json.loads(path.read_text())
    stamp=datetime.fromisoformat(data["timestamp"].replace("Z","+00:00"))
    if stamp.tzinfo is None or stamp>now+timedelta(minutes=5): raise ValueError("Invalid snapshot timestamp")
    if not isinstance(data["events"],list) or not isinstance(data["health"],list): raise ValueError("Invalid snapshot schema")
    if any(not isinstance(row,dict) or not all(k in row for k in ("date","asset","title","category","source","precision")) for row in data["events"]): raise ValueError("Invalid event row")
    return data["events"],data["health"],stamp,max(0,(now-stamp).total_seconds()/3600)

def render():
    import streamlit as st
    import pandas as pd
    st.subheader("Upcoming events & catalysts")
    cached=st.cache_data(ttl=60,show_spinner=False)(read_snapshot)
    if st.button("Reload saved events",key="event_refresh"): cached.clear()
    try:
        rows,health,stamp,age=cached()
        st.caption(f"Background snapshot: {stamp.astimezone(ZoneInfo('America/Chicago')):%b %d %Y %H:%M %Z} · {age:.1f} hours old")
        if age>5: st.warning("Event snapshot delayed or stale. Coverage may be incomplete.")
    except (OSError,ValueError,KeyError,TypeError) as exc:
        st.warning("Saved event snapshot unavailable; using on-demand sources. "+type(exc).__name__)
        rows,health=st.cache_data(ttl=900,show_spinner=False)(load)()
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
        for col in ("relevance","impact_direction"):
            if col not in d: d[col]=""
            d[col]=d[col].fillna("")
        st.dataframe(d[["Dallas time","asset","title","category","relevance","impact_direction","precision","source"]],hide_index=True,column_config={"source":st.column_config.LinkColumn("Source")})
    else: st.warning("No verified upcoming events retrieved for this window. Coverage is incomplete.")
    with st.expander("Confirmed ETF launch history"):
        history=pd.DataFrame(confirmed_launches())
        history["Launch date"]=pd.to_datetime(history.date,utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        st.dataframe(history[["Launch date","asset","title","source"]],hide_index=True,column_config={"source":st.column_config.LinkColumn("Primary source")})
    with st.expander("Event source health"):
        for item in health: st.write(item)
        st.caption("Exchange listings and project catalysts are not yet automated. ETF launch discovery is bounded to recent SEC filings; Nasdaq title-based listing monitoring is included; other exchange and issuer feeds are not yet covered. Decision deadlines are extracted only from explicit SEC designations in retrieved notices; coverage is incomplete. Federal Register comment and effective dates are distinct from decision deadlines.")
        st.markdown("[Official FOMC calendar]("+FED+") · [SEC exchange rule filings]("+SEC_RULES+")")
    st.caption("Scheduled events are not trade signals. Technical confirmation is not evaluated here.")
