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
    def tile(col,label,value,color,detail,percent=None):
        import streamlit.components.v1 as components
        valid=value!="Unavailable"
        color=color if valid else "#94a3b8"
        ring=""
        if valid and isinstance(percent,(int,float)) and math.isfinite(percent) and 0<=percent<=100:
            ring=f'<svg viewBox="0 0 48 48" width="54" height="54"><circle cx="24" cy="24" r="19" fill="none" stroke="#334155" stroke-width="5"/><circle class="ring" cx="24" cy="24" r="19" fill="none" stroke="{color}" stroke-width="5" pathLength="100" stroke-dasharray="{percent} 100" transform="rotate(-90 24 24)"/></svg>'
        components.html(f"""<style>
        *{{box-sizing:border-box}}body{{margin:0;font:14px system-ui;color:#e2e8f0}}
        .tile{{position:relative;overflow:hidden;border:1px solid {color};border-radius:15px;padding:15px;background:linear-gradient(130deg,#101a2d,#17263c);height:124px}}
        .tile:after{{content:"";position:absolute;inset:0;pointer-events:none;background:linear-gradient(110deg,transparent 30%,{color}18 50%,transparent 70%);transform:translateX(-100%);animation:sweep 4s infinite}}
        .value{{font-size:clamp(18px,6vw,27px);font-weight:750;color:{color};margin:7px 0;overflow-wrap:anywhere}}
        .row{{display:flex;justify-content:space-between;align-items:center;gap:4px}}
        .dot{{display:inline-block;width:8px;height:8px;border-radius:50%;background:{color};animation:pulse 2s infinite}}
        .ring{{animation:reveal 1.2s ease-out}}
        @keyframes sweep{{70%,100%{{transform:translateX(100%)}}}}
        @keyframes pulse{{50%{{opacity:.35;box-shadow:0 0 10px {color}}}}}
        @keyframes reveal{{from{{stroke-dasharray:0 100}}}}
        @media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
        </style><div class="tile"><div class="row"><span>{escape(label)}</span><span class="dot" aria-hidden="true"></span></div><div class="row"><div class="value">{escape(value)}</div>{ring}</div><small>{escape(detail)}</small></div>""",height=132,scrolling=False)
    t,d,s,l,x=(data(k) for k in ("technical","dominance","sentiment","liquidity","derivatives"))
    a,b,c=st.columns(3)
    tile(a,"BTC price",("$"+fmt(t["live_price"],",.2f") if t.get("live_price") is not None else "Unavailable"),"#38bdf8","Live ticker")
    tile(b,"BTC dominance",fmt(d.get("btc_d"),".2f")+("%" if d else ""),"#a78bfa",str(d.get("provider","Market share")),d.get("btc_d"))
    tile(c,"Fear & Greed",fmt(s.get("score"),".0f"),"#f59e0b",str(s.get("classification","Unavailable")),s.get("score"))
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
            with st.status("Refreshing market evidence…",expanded=True) as loading:
                st.write("Checking market sources and timestamps")
                d=live_snapshot()
                loading.update(label="Market refresh finished",state="complete",expanded=False)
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
            st.markdown("### :"+("green" if decision["state"]=="WATCH" else "red" if decision["state"]=="EXIT REVIEW" else "orange")+"["+decision["state"]+"]")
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
