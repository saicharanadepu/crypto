import json,time
from pathlib import Path
from datetime import datetime
import streamlit as st
import math
from html import escape

def visual_widgets(w):
    def data(name):
        r=w.get(name,{})
        return r.get("data",{}) if r.get("status")=="ok" else {}
    def fmt(v, pattern):
        return format(v,pattern) if isinstance(v,(int,float)) and math.isfinite(v) else "Unavailable"
    def tile(col,label,value,color,detail):
        col.markdown(f'<div style="border:1px solid {color};border-left:5px solid {color};border-radius:12px;padding:14px;background:rgba(120,130,150,.08);min-height:112px"><small>{escape(label)}</small><div style="font-size:1.5rem;font-weight:700;color:{color}">{escape(value)}</div><small>{escape(detail)}</small></div>',unsafe_allow_html=True)
    t,d,s,l,x=(data(k) for k in ("technical","dominance","sentiment","liquidity","derivatives"))
    a,b,c=st.columns(3)
    tile(a,"BTC price",("$"+fmt(t["live_price"],",.2f") if t.get("live_price") is not None else "Unavailable"),"#38bdf8","Live ticker")
    tile(b,"BTC dominance",fmt(d.get("btc_d"),".2f")+("%" if d else ""),"#a78bfa",str(d.get("provider","Market share")))
    tile(c,"Fear & Greed",fmt(s.get("score"),".0f"),"#f59e0b",str(s.get("classification","Unavailable")))
    score=s.get("score")
    if isinstance(score,(int,float)) and 0<=score<=100:
        st.progress(float(score)/100,text="Fear & Greed index (0–100)")
    a,b,c=st.columns(3)
    tile(a,"Stablecoin supply",("$"+fmt(l["stablecoin_supply_usd"]/1e9,",.2f")+"B") if l.get("stablecoin_supply_usd") is not None else "Unavailable","#2dd4bf","Circulating USD-pegged supply")
    rate=x.get("funding_rate")
    tile(b,"Funding rate",fmt(rate,".4%"),"#f59e0b","Perpetual funding")
    tile(c,"Open interest",fmt(x.get("open_interest_contracts"),",.0f"),"#a78bfa","Contracts")
    st.markdown("#### Trend alignment")
    cols=st.columns(3)
    for col,key in zip(cols,("Daily","4H","1H")):
        trend=t.get("frames",{}).get(key,{}).get("trend","unavailable")
        tile(col,key,trend.title(),{"bullish":"#22c55e","bearish":"#ef4444","mixed":"#eab308"}.get(trend,"#94a3b8"),"Completed candles")
    st.markdown("#### Data source health")
    cols=st.columns(5)
    for col,key in zip(cols,("technical","dominance","liquidity","sentiment","derivatives")):
        status=w.get(key,{}).get("status","unavailable")
        col.markdown(("🟢" if status=="ok" else "⚪")+" **"+key.title()+"**")
        col.caption(status.title())


@st.cache_data(ttl=300, show_spinner=False)
def live_snapshot():
    from btc_live_worker import collect, scenario
    from datetime import timezone
    workers=collect()
    return {"generated_at":datetime.now(timezone.utc).isoformat(),
            "workers":workers,"scenario":scenario(workers),"new_alert":False}

@st.cache_data(ttl=300, show_spinner=False)
def live_dominance():
    from btc_live_worker import dominance
    try:
        return {"status":"ok","data":dominance(),"max_age":1800}
    except Exception as exc:
        return {"status":"unavailable","error":str(exc)}

@st.fragment(run_every="60s")
def render():
    st.markdown("""<style>
    @keyframes cherry-flow {from{background-position:0% 50%}to{background-position:200% 50%}}
    .cherry-flow{height:4px;border-radius:8px;background:linear-gradient(90deg,#38bdf8,#a78bfa,#2dd4bf,#38bdf8);background-size:200% 100%;animation:cherry-flow 3s linear infinite}
    @media(prefers-reduced-motion:reduce){.cherry-flow{animation:none}}
    </style>""",unsafe_allow_html=True)
    st.subheader("BTC Intelligence — Live market terminal")
    st.markdown('<div class="cherry-flow"></div>',unsafe_allow_html=True)
    st.caption("Auto-check every 60 seconds • animation indicates monitoring, not price movement")
    p=Path("data/btc_live.json")
    force=st.button("Refresh BTC sources now",key="v6_btc_refresh")
    if force:
        live_snapshot.clear()
        live_dominance.clear()
    try:
        d={}
        try:
            import requests
            response=requests.get("https://raw.githubusercontent.com/saicharanadepu/crypto/main/data/btc_live.json",timeout=5,headers={"Cache-Control":"no-cache"})
            response.raise_for_status()
            d=response.json()
        except Exception:
            try: d=json.loads(p.read_text())
            except (OSError,ValueError): pass
        try:
            age=time.time()-datetime.fromisoformat(d["generated_at"]).timestamp()
        except (KeyError,ValueError,TypeError,OverflowError): age=float("inf")
        if force or not 0<=age<=900 or d.get("workers",{}).get("technical",{}).get("status")!="ok":
            with st.spinner("Refreshing market evidence…"):
                d=live_snapshot()
            st.caption("Source: direct public-data refresh (five-minute cache)")
        else:
            st.caption("Source: background snapshot")
        age=time.time()-datetime.fromisoformat(d["generated_at"]).timestamp()
        st.caption("Last scan: "+d["generated_at"])
        if not 0<=age<=900: st.warning("Snapshot stale; scenarios suppressed.");return
        w=d["workers"]
        for name,r in w.items():
            if r["status"]=="ok":
                v=r["data"]; stamp=v.get("source_time",v.get("candle_end",0))
                if not -60<=time.time()-stamp<=r["max_age"]: w[name]={"status":"stale"}
        if w.get("dominance",{}).get("status")!="ok":
            refreshed=live_dominance()
            w["dominance"]=refreshed
        visual_widgets(w)
        t=w.get("technical",{})
        if t.get("status")=="ok" and t["data"].get("model")=="swing_v52":
            v=t["data"]; b,c=st.columns(2)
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
