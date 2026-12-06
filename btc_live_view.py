import json,time
from pathlib import Path
from datetime import datetime
import streamlit as st
import math
from html import escape

def visual_widgets(w):
    import streamlit.components.v1 as components
    def data(k):
        r=w.get(k,{})
        return r.get("data",{}) if r.get("status")=="ok" else {}
    def fmt(v,pattern,prefix="",suffix=""):
        return prefix+format(v,pattern)+suffix if isinstance(v,(int,float)) and math.isfinite(v) else "Unavailable"
    def tile(label,value,color,detail,percent=None,center=""):
        if value=="Unavailable": color="#94a3b8"
        ring=""
        if isinstance(percent,(int,float)) and math.isfinite(percent) and 0<=percent<=100:
            ring=f'<svg viewBox="0 0 80 80" class="ring"><circle cx="40" cy="40" r="34" fill="none" stroke="#334155" stroke-width="8"/><circle class="arc" cx="40" cy="40" r="34" fill="none" stroke="{color}" stroke-width="8" pathLength="100" stroke-dasharray="{percent} 100" transform="rotate(-90 40 40)"/><text x="40" y="45" text-anchor="middle" fill="{color}" font-size="15" font-weight="700">{escape(center)}</text></svg>'
        return f'<div class="tile" style="--c:{color}"><small>{escape(label)}</small><div class="row"><strong>{escape(value)}</strong>{ring}</div><span>{escape(detail)}</span></div>'
    t,d,s,l,x=(data(k) for k in ("technical","dominance","sentiment","liquidity","derivatives"))
    score=s.get("score")
    sentiment_color="#f87171" if isinstance(score,(int,float)) and score<45 else "#4ade80" if isinstance(score,(int,float)) and score>=55 else "#facc15"
    supply=l.get("stablecoin_supply_usd")
    cards=[
        tile("₿ BITCOIN",fmt(t.get("live_price"),",.2f","$"),"#38bdf8","Market price"),
        tile("BTC DOMINANCE",fmt(d.get("btc_d"),".2f",suffix="%"),"#a78bfa",str(d.get("provider","Market share")),d.get("btc_d"),"BTC"),
        tile("FEAR & GREED",fmt(score,".0f"),sentiment_color,str(s.get("classification","Unavailable")),score,fmt(score,".0f")),
        tile("STABLECOIN SUPPLY",fmt(supply/1e9 if isinstance(supply,(int,float)) else None,",.2f","$","B"),"#2dd4bf","USD-pegged circulating supply"),
        tile("FUNDING RATE",fmt(x.get("funding_rate"),".4%"),"#f59e0b","Perpetual funding"),
        tile("OPEN INTEREST",fmt(x.get("open_interest_contracts"),",.0f"),"#a78bfa","Contracts")]
    trends=[]
    for key in ("Daily","4H","1H"):
        trend=t.get("frames",{}).get(key,{}).get("trend","unavailable")
        color={"bullish":"#4ade80","bearish":"#f87171","mixed":"#facc15"}.get(trend,"#94a3b8")
        symbol={"bullish":"▲","bearish":"▼","mixed":"◆"}.get(trend,"–")
        trends.append(f'<div class="trend" style="--c:{color}"><small>{key.upper()}</small><div>{symbol} {escape(trend.title())}</div></div>')
    health=[]
    for k in ("technical","dominance","liquidity","sentiment","derivatives"):
        status=w.get(k,{}).get("status","unavailable")
        color="#2dd4bf" if status=="ok" else "#94a3b8"
        health.append(f'<span style="--c:{color}"><i></i>{k.title()} · {escape(status)}</span>')
    components.html("""<style>
    *{box-sizing:border-box}body{margin:0;font:15px system-ui;color:#e2e8f0;background:#0b1220}
    .terminal{padding:18px;border-radius:16px;background:#0b1220}
    header,.row{display:flex;justify-content:space-between;align-items:center;gap:8px}
    header{margin-bottom:16px}header b{font-size:20px}header span{color:#2dd4bf;font-size:12px}
    .flow{height:6px;border-radius:8px;background:linear-gradient(90deg,#38bdf8,#a78bfa,#2dd4bf,#38bdf8);background-size:200% 100%;animation:flow 3s linear infinite;margin-bottom:18px}
    .grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px}
    .tile,.trend{position:relative;overflow:hidden;border:1px solid var(--c);border-radius:16px;background:linear-gradient(130deg,#111b2c,#19263b);padding:18px}
    .tile{height:146px;display:flex;flex-direction:column;justify-content:space-between}
    .tile:after{content:"";position:absolute;inset:0;background:linear-gradient(110deg,transparent 30%,#ffffff12 50%,transparent 70%);animation:sweep 4s infinite;pointer-events:none}
    small{color:#cbd5e1;font-size:13px}.tile strong{color:var(--c);font-size:clamp(18px,3.5vw,29px);overflow-wrap:anywhere}.tile span{color:#cbd5e1;font-size:13px}
    .ring{width:64px;height:64px;flex-shrink:0}.arc{animation:reveal 1.4s ease-out}
    h4{font-size:13px;font-weight:500;margin:20px 0 10px}.trends{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.trend div{color:var(--c);margin-top:12px}
    .health{display:flex;flex-wrap:wrap;gap:10px 18px;font-size:12px;color:#cbd5e1}.health i,header i{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--c,#2dd4bf);margin-right:5px;animation:pulse 2s infinite}
    @keyframes flow{to{background-position:200% 0}}@keyframes sweep{0%{transform:translateX(-100%)}70%,100%{transform:translateX(100%)}}@keyframes pulse{50%{opacity:.35}}@keyframes reveal{from{stroke-dasharray:0 100}}
    @media(max-width:480px){.terminal{padding:9px}.tile,.trend{padding:10px}.ring{width:42px;height:42px}.tile strong{font-size:18px}.trend div{font-size:12px}}
    @media(prefers-reduced-motion:reduce){*{animation:none!important}}
    </style><div class="terminal"><header><b>CHERRY CRYPTO</b><span><i></i> MARKET MONITOR</span></header><div class="flow"></div><div class="grid">"""+ "".join(cards)+ '</div><h4>TREND INTELLIGENCE</h4><div class="trends">'+ "".join(trends)+'</div><h4>DATA SOURCE HEALTH</h4><div class="health">'+ "".join(health)+'</div></div>',height=790,scrolling=True)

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
