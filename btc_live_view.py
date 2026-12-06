import json,time
from pathlib import Path
from datetime import datetime, timezone
import streamlit as st
import math
from html import escape

def visual_widgets(w, live_quote=None):
    import streamlit.components.v1 as components
    def data(k):
        r=w.get(k,{})
        return r.get("data",{}) if r.get("status")=="ok" else {}
    def fmt(v,pattern,prefix="",suffix=""):
        return prefix+format(v,pattern)+suffix if isinstance(v,(int,float)) and math.isfinite(v) else "Unavailable"
    def tile(label,value,color,detail,percent=None,center=""):
        if value=="Unavailable": color="#B8C5D6"
        ring=""
        if isinstance(percent,(int,float)) and math.isfinite(percent) and 0<=percent<=100:
            ring=f'<svg viewBox="0 0 80 80" class="ring"><circle cx="40" cy="40" r="34" fill="none" stroke="#334155" stroke-width="8"/><circle class="arc" cx="40" cy="40" r="34" fill="none" stroke="{color}" stroke-width="8" pathLength="100" stroke-dasharray="{percent} 100" transform="rotate(-90 40 40)"/><text x="40" y="45" text-anchor="middle" fill="{color}" font-size="19" font-weight="750">{escape(center)}</text></svg>'
        return f'<div class="tile" style="--c:{color}"><small><span class="metric-icon">{escape({"₿ BITCOIN":"₿","BTC DOMINANCE":"◕","FEAR & GREED":"◴","STABLECOIN SUPPLY":"▤","FUNDING RATE":"%","OPEN INTEREST":"▱"}.get(label,""))}</span>{escape(label.replace("₿ ",""))}</small><div class="row"><strong>{escape(value)}</strong>{ring}</div><span>{escape(detail)}</span></div>'
    t,d,s,l,x=(data(k) for k in ("technical","dominance","sentiment","liquidity","derivatives"))
    score=s.get("score")
    sentiment_color="#fb7185" if isinstance(score,(int,float)) and score<45 else "#4ade80" if isinstance(score,(int,float)) and score>=55 else "#facc15"
    supply=l.get("stablecoin_supply_usd")
    cards=[
        tile("₿ BITCOIN",fmt(live_quote,",.2f","$"),"#60A5FA","Bitstamp · live quote"),
        tile("BTC DOMINANCE",fmt(d.get("btc_d"),".2f",suffix="%"),"#B5BDF9",str(d.get("provider","Market share")),None,"BTC"),
        tile("FEAR & GREED",fmt(score,".0f",suffix=" / 100"),sentiment_color,str(s.get("classification","Unavailable")),None,fmt(score,".0f")),
        tile("STABLECOIN SUPPLY",fmt(supply/1e9 if isinstance(supply,(int,float)) else None,",.2f","$","B"),"#34d399","USD-pegged circulating supply"),
        tile("FUNDING RATE",fmt(x.get("funding_rate"),".4%"),"#f59e0b","Perpetual funding"),
        tile("OPEN INTEREST",fmt(x.get("open_interest_contracts"),",.0f"),"#B5BDF9","Contracts")]
    funding=x.get("funding_rate")
    pc,dc=d.get("price_change_24h"),d.get("dominance_change_24h_pp")
    rotation,rotation_color="● Rotation data unavailable","#94a3b8"
    if all(isinstance(v,(int,float)) and math.isfinite(v) for v in (pc,dc)):
        if abs(pc)<.1 or abs(dc)<.05: rotation,rotation_color="● Mixed / flat","#facc15"
        elif pc>0 and dc>0: rotation,rotation_color="▲ BTC-led rally","#4ade80"
        elif pc>0 and dc<0: rotation,rotation_color="↗ Altcoin rotation","#60a5fa"
        elif pc<0 and dc>0: rotation,rotation_color="▼ Altcoins underperforming","#fb7185"
        else: rotation,rotation_color="▼ BTC underperforming","#fb7185"
        rotation+=f" · BTC {pc:+.2f}% / D {dc:+.2f}pp (24h)"
    items=[("Bitcoin","● Price alone gives no directional signal","#94a3b8"),("BTC dominance",rotation,rotation_color),("Fear & Greed","▼ Selling pressure risk; possible accumulation, bottom unconfirmed" if isinstance(score,(int,float)) and score<45 else "▲ Risk appetite improving; watch overheating" if isinstance(score,(int,float)) and score>=55 else "● Neutral / unavailable",sentiment_color),("Stablecoin supply","● Potential buying power; deployment unconfirmed","#94a3b8"),("Funding","● Balanced funding; no strong squeeze signal" if isinstance(funding,(int,float)) and abs(funding)<.0001 else "↑ Longs pay shorts" if isinstance(funding,(int,float)) and funding>0 else "↓ Shorts pay longs" if isinstance(funding,(int,float)) else "? Unavailable","#facc15"),("Open interest","● Outstanding leverage; liquidation direction unconfirmed","#94a3b8")]
    interpretation="".join(f'<div class="tile" style="--c:{color}"><small>{escape(name)}</small><span style="color:{color}">{escape(reason)}</span></div>' for name,reason,color in items)
    health=[]
    operational=0
    for k in ("technical","dominance","liquidity","sentiment","derivatives"):
        status=w.get(k,{}).get("status","unavailable")
        operational+=int(status=="ok")
        color="#4ade80" if status=="ok" else "#fbbf24" if status=="stale" else "#fb7185"
        health.append(f'<span style="--c:{color}"><i></i>{k.title()} · {escape(status.upper())}</span>')
    scanner=st.session_state.get("background_health",{"label":"Market scanner unavailable","color":"#fb7185"})
    health.append(f'<span style="--c:{escape(scanner["color"])}"><i></i>{escape(scanner["label"])}</span>')
    safeguards="BTC dominance alone does not establish altcoin rotation. News is not configured in this engine. No calibrated probabilities or automatic trade execution."
    css="""<style>
    *{box-sizing:border-box}body{margin:0;font:14px system-ui,-apple-system,"Segoe UI",sans-serif;color:#F8FAFC;background:#0B1120}
    .terminal{padding:12px;border-radius:14px;background:linear-gradient(125deg,#061827,#09283c);border:1px solid #38bdf8;height:100%;display:flex;flex-direction:column;gap:5px}.terminal h4{margin:0;padding:2px 0 5px;border-bottom:1px solid #334155;font-size:16px}.terminal .grid{flex:1;grid-auto-rows:1fr}.terminal .tile{height:auto;min-height:64px}.split{display:grid;grid-template-columns:3fr 2fr;gap:14px;align-items:start}.split h4{margin:0 0 10px}
    header,.row{display:flex;justify-content:space-between;align-items:center;gap:8px}
    header{margin-bottom:16px}header b{font-size:20px}header span{color:#34d399;font-size:13px}
    .flow{height:6px;border-radius:8px;background:linear-gradient(90deg,#60A5FA,#B5BDF9,#34d399,#60A5FA);background-size:200% 100%;animation:flow 3s linear infinite;margin-bottom:18px}
    .grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
    .tile,.trend{position:relative;overflow:hidden;border:1px solid var(--c);border-radius:16px;background:linear-gradient(135deg,#071e30,#0a2639);padding:7px}
    .tile{height:68px;display:flex;flex-direction:column;justify-content:space-between}
    .metric-icon{box-shadow:0 0 10px color-mix(in srgb,var(--c) 30%,transparent);display:inline-flex;align-items:center;justify-content:center;width:25px;height:25px;margin-right:7px;border-radius:50%;background:color-mix(in srgb,var(--c) 18%,transparent);color:var(--c);font-size:19px;font-weight:600;vertical-align:middle}.tile small{display:flex;align-items:center;font-size:12px;letter-spacing:0}.tile{transition:transform .18s ease,box-shadow .18s ease}.tile:hover{transform:none;box-shadow:none}.tile:after{content:"";position:absolute;inset:0;background:linear-gradient(110deg,transparent 30%,#ffffff07 50%,transparent 70%);animation:none;pointer-events:none}
    small{color:#F8FAFC;font-size:13px;font-weight:400;letter-spacing:.025em}.tile strong{color:var(--c);font-size:24px;font-weight:600;letter-spacing:0;font-variant-numeric:tabular-nums;line-height:1.2;overflow-wrap:anywhere}.tile span{color:#dbe5f1;font-size:13px;font-weight:400;line-height:1.3}
    .ring{width:52px;height:52px;flex-shrink:0}.arc{animation:reveal 1.4s ease-out}
    h4{font-size:15px;font-weight:700;margin:20px 0 10px}.trends{display:grid;grid-template-columns:1fr;gap:10px}.trend{min-height:74px;display:flex;align-items:center;justify-content:space-between;gap:8px}.trend div{color:var(--c);margin:0;font-size:16px;font-weight:500}
    .healthbar{margin-top:10px;padding:9px 12px;border:1px solid #334155;border-radius:10px;background:linear-gradient(135deg,#081b2b,#0b293d);display:flex;align-items:center;flex-wrap:wrap;gap:8px 16px;font-size:15px}.health{display:flex;flex:1;flex-wrap:wrap;gap:6px 16px;font-size:15px;color:#F8FAFC}.healthbar details{margin-left:auto}.healthbar summary{cursor:pointer;color:#93C5FD;font-size:18px;list-style:none}.healthbar details[open]{flex-basis:100%}.healthbar details p{margin:4px 0;line-height:1.5;color:#D5DFEC}.health i,header i{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--c,#34d399);margin-right:5px;animation:pulse 2s infinite}
    @keyframes flow{to{background-position:200% 0}}@keyframes sweep{0%{transform:translateX(-100%)}70%,100%{transform:translateX(100%)}}@keyframes pulse{50%{opacity:.35}}@keyframes reveal{from{stroke-dasharray:0 100}}
    @media(max-width:900px){.split{grid-template-columns:1fr}.trends{grid-template-columns:repeat(3,minmax(0,1fr))}} @media(max-width:480px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}.trends{grid-template-columns:1fr}.terminal{padding:0}.tile,.trend{padding:10px}.ring{width:42px;height:42px}.tile strong{font-size:18px}.trend div{font-size:13px}}
    @media(prefers-reduced-motion:reduce){*{animation:none!important}}
    </style>"""
    toggle="""<button style="float:right;background:#12384b;color:#dbeafe;border:1px solid #60a5fa;border-radius:5px;cursor:pointer" onclick="var a=document.getElementById('raw-market'),b=document.getElementById('market-interpretation');a.style.display=a.style.display==='none'?'grid':'none';b.style.display=a.style.display==='none'?'grid':'none'">ⓘ Interpretation</button>"""
    rotation_badge=f'<div style="border:1px solid {rotation_color};border-radius:7px;padding:6px 9px;color:{rotation_color};font-weight:600;font-size:13px">MARKET ROTATION · {escape(rotation)}</div>'
    market_markup=css+'<div class="terminal"><h4>▥ MARKET INTELLIGENCE'+toggle+'</h4>'+rotation_badge+'<div id="market-interpretation" class="grid" style="display:none">'+interpretation+'</div><div id="raw-market" class="grid">'+ "".join(cards)+'</div></div>'
    return market_markup, css+'<div class="healthbar"><b>Data health · '+str(operational)+'/5 operational</b><div class="health">'+ "".join(health)+'</div><details><summary aria-label="Research safeguards" title="Research safeguards">ⓘ</summary><p>'+escape(safeguards)+'</p></details></div>'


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

@st.fragment(run_every="5s")
def render(daily=None):
    st.markdown("""<style>
    @keyframes cherry-flow {from{background-position:0% 50%}to{background-position:200% 50%}}
    .cherry-flow{height:4px;border-radius:8px;background:linear-gradient(90deg,#60A5FA,#B5BDF9,#34d399,#60A5FA);background-size:200% 100%;animation:cherry-flow 3s linear infinite}
    @media(prefers-reduced-motion:reduce){.cherry-flow{animation:none}}
    </style>""",unsafe_allow_html=True)
    p=Path("data/btc_live.json")
    force=st.session_state.pop("btc_toolbar_refresh",False)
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
            with st.spinner("Checking market sources and timestamps…"):
                d=live_snapshot()
            source="Direct public data · five-minute cache"
        else:
            source="Background snapshot"
        age=time.time()-datetime.fromisoformat(d["generated_at"]).timestamp()
        import streamlit.components.v1 as components
        stamp=escape(str(d["generated_at"]))
        fresh=0<=age<=900
        color="#34d399" if fresh else "#fbbf24"
        status="Snapshot within freshness limit" if fresh else "Snapshot stale"
        if not 0<=age<=900: st.warning("Snapshot stale; scenarios suppressed.");return
        w=d["workers"]
        for name,r in w.items():
            if r["status"]=="ok":
                v=r["data"]; stamp=v.get("source_time",v.get("candle_end",0))
                if not -60<=time.time()-stamp<=r["max_age"]: w[name]={"status":"stale"}
        if w.get("dominance",{}).get("status")!="ok":
            refreshed=live_dominance()
            w["dominance"]=refreshed
        from btc_reversal import spot_quote
        quote=spot_quote("BTC")
        market_markup,health_markup=visual_widgets(w,quote)
        decision_markup=None
        t=w.get("technical",{})
        if t.get("status")=="ok" and t["data"].get("model")=="swing_v52" and quote is not None:
            v=t["data"]
            from institutional_v6 import assess
            import streamlit.components.v1 as components
            decision=assess(w)
            state=decision["state"]
            color={"WATCH":"#4ade80","EXIT REVIEW":"#fb7185","WAIT":"#facc15"}.get(state,"#B8C5D6")
            rows=[]
            for key in ("Daily","4H","1H"):
                f=v["frames"][key]
                trend=f["trend"]
                tc={"bullish":"#4ade80","bearish":"#fb7185","mixed":"#facc15"}.get(trend,"#B8C5D6")
                lo,hi,price=float(f["support"]),float(f["resistance"]),float(quote)
                pos=max(0,min(100,100*(price-lo)/(hi-lo))) if hi>lo else 50
                rows.append(f'<section style="--trend:{tc};border-color:{tc}88;background:linear-gradient(135deg,{tc}20,#091f31 85%)"><div class="line"><b>{ {"Daily":"▦","4H":"◷","1H":"ϟ"}.get(key,"") } {key}</b><b style="color:{tc}">{escape({"bullish":"▲ ","bearish":"▼ ","mixed":"◆ "}.get(trend,"")+trend.title())}</b></div><div class="line labels"><span>Support · ${lo:,.2f}</span><span>Resistance · ${hi:,.2f}</span></div><div class="track"><i style="left:{pos:.2f}%"></i></div><small>Live price: ${price:,.2f}</small><div class="range-state">{"↓ Below support" if price<lo else "↑ Above resistance" if price>hi else "● Within range"}</div></section>')
            decision_markup="""<style>
            *{box-sizing:border-box}body{margin:0;background:#0B1120;color:#F8FAFC;font:14px system-ui,-apple-system,"Segoe UI",sans-serif}
            main{padding:12px;border:1px solid #60A5FA;border-radius:14px;background:linear-gradient(135deg,#081b2b,#0b293d);margin:0;height:100%;display:flex;flex-direction:column}.head>b{font-size:16px}.head{padding:0 0 4px;border-bottom:1px solid #334155}.head strong{font-size:15px;color:var(--c)}.head{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px}.signal{display:inline-flex;align-items:center;gap:7px;border:1px solid var(--c);border-radius:20px;padding:5px 10px}.head details{flex-basis:100%;font-size:15px;color:#D5DFEC}.head small{display:block;margin-top:5px;font-size:15px}
            .grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:8px;flex:1}section{padding:7px 10px;border:1px solid #334155;border-radius:10px;background:#091f31}
            .line{display:flex;justify-content:space-between;gap:8px}.labels{font-size:14px;margin-top:4px;flex-wrap:wrap;color:#D5DFEC}.track{height:8px;background:linear-gradient(90deg,var(--trend,#94a3b8),#334155);border-radius:8px;position:relative;margin:6px 5px}.track i{box-shadow:0 0 10px #38bdf8;position:absolute;top:-4px;width:15px;height:15px;border:2px solid white;background:var(--trend,#94a3b8);border-radius:50%;transform:translateX(-50%);animation:pulse 2s infinite}small{color:#F8FAFC;font-size:15px}.range-state{margin-top:5px;color:#dbeafe;font-size:14px}.note{margin-top:4px;color:#D5DFEC;font-size:15px}@keyframes pulse{50%{box-shadow:0 0 10px #60A5FA}}@media(prefers-reduced-motion:reduce){*{animation:none!important}}@media(max-width:1100px){.grid{grid-template-columns:1fr}}
            </style><main style="--c:"""+color+'"><div class="head"><b>◎ INSTITUTIONAL DECISION CENTER</b><strong class="signal">'+escape({"WATCH":"↑ Entry watch","EXIT REVIEW":"↓ Exit review","WAIT":"◷ Wait"}.get(state,state))+'</strong><details><summary>Signal methodology</summary><small>'+escape(decision["reason"])+'<br>Trend alignment uses completed candles and 20/50-period averages. Range markers show live price relative to historical levels, not an entry signal.</small></details></div><div class="grid">'+''.join(rows)+'</div></main>'
            if decision.get("missing"): st.warning("Missing evidence: "+", ".join(decision["missing"]))
            if d.get("new_alert"): st.info("New swing alignment state in latest scan.")
        else:
            decision_markup='<style>main{padding:16px;color:#F8FAFC}</style><main>Technical scenario unavailable.</main>'
        _paired_panels(market_markup,decision_markup)
        if daily is not None:
            from btc_reversal import render as render_reversal
            render_reversal(daily, t.get('data',{}).get('live_price') if t.get('status')=='ok' else None)
        _flow_panel(health_markup)
        st.markdown("""<style>[data-testid="stExpander"] details > summary{background:linear-gradient(135deg,#081b2b,#0b293d)!important;color:#F8FAFC!important}[data-testid="stExpander"] details > summary p{color:#F8FAFC!important;font-weight:600}</style>""",unsafe_allow_html=True)
        with st.expander("Detailed source evidence"):
            rows=[]
            for name, evidence in w.items():
                if not isinstance(evidence, dict): continue
                data=evidence.get("data") or {}
                if not isinstance(data, dict): data={}
                stamp=data.get("source_time")
                try:
                    updated=datetime.fromtimestamp(float(stamp), timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                except (ValueError, TypeError, OverflowError, OSError):
                    updated="Not reported"
                status=str(evidence.get("status","unavailable"))
                rows.append({"Source":name.title(),"Status":("🟢 " if status=="ok" else "🟡 " if status=="stale" else "🔴 ")+status.upper(),"Provider":data.get("provider") or evidence.get("provider") or ({"liquidity":"DefiLlama","derivatives":"OKX","sentiment":"Alternative.me","technical":"Bitstamp"}.get(name,"Not reported") if status=="ok" else "Not reported"),"Updated":updated})
            cells="".join("<tr>"+"".join("<td>"+escape(str(row[key]))+"</td>" for key in ("Source","Status","Provider","Updated"))+"</tr>" for row in rows)
            st.markdown("""<style>.btc-evidence-wrap{overflow-x:auto}.btc-evidence{width:100%;border-collapse:collapse;color:#F8FAFC;background:#091f31;font-size:15px}.btc-evidence th,.btc-evidence td{padding:10px 12px;text-align:left;border-bottom:1px solid #334155;color:#F8FAFC}.btc-evidence th{background:#243247;color:#F8FAFC}.btc-evidence tr:nth-child(even){background:linear-gradient(135deg,#081b2b,#0b293d)}</style><div class="btc-evidence-wrap"><table class="btc-evidence"><thead><tr><th>Source</th><th>Status</th><th>Provider</th><th>Updated</th></tr></thead><tbody>"""+cells+"</tbody></table></div>",unsafe_allow_html=True)
            st.download_button("Download raw source evidence",json.dumps(w,indent=2,default=str),file_name="btc_source_evidence.json",mime="application/json",key="btc_evidence_download")
    except (ValueError,KeyError,TypeError) as e: st.warning("Invalid research snapshot: "+str(e))


def _flow_panel(markup):
    """Render static dashboard HTML in normal page flow, with isolated CSS."""
    import streamlit as st
    css, body = markup.split("</style>", 1)
    css = css.split("<style>", 1)[1].replace("body{", ":scope{")
    st.html('<style>@scope (.cherry-flow-panel) {' + css + '}</style><div class="cherry-flow-panel">' + body + '</div>')


def _paired_panels(market, decision):
    def scoped(markup, name):
        css, body = markup.split("</style>", 1)
        css = css.split("<style>", 1)[1].replace("body{", ":scope{")
        return '<style>@scope (.'+name+') {'+css+'}</style><div class="'+name+'">'+body+'</div>'
    st.html('<style>.cherry-overview-pair{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px;align-items:stretch}.cherry-overview-pair>div{min-width:0}@media(max-width:1000px){.cherry-overview-pair{grid-template-columns:1fr}}</style><div class="cherry-overview-pair">'+scoped(market,"cherry-market-panel")+scoped(decision,"cherry-decision-panel")+'</div>')
