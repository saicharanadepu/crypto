"""Read-only BTC report; no fabricated results or local ephemeral writes."""
import json
from pathlib import Path
import pandas as pd
import streamlit as st

FRAMES=("1M","5M","15M","30M","1H","4H")
def render(asset="BTC"):
    if asset not in ("BTC","ETH","SOL","ZEC","XAU"): raise ValueError("Unsupported asset")
    origin=asset
    assets=["BTC","ETH","SOL","ZEC","XAU"]
    asset=st.selectbox("Asset",assets,index=assets.index(origin),format_func=lambda x: {"BTC":"BTC — Bitcoin","ETH":"ETH — Ethereum","SOL":"SOL — Solana","ZEC":"ZEC — Zcash","XAU":"XAU — Gold"}[x],key=origin.lower()+"_report_coin_list")
    prefix=asset.lower()+"_perf"
    st.subheader(f"{asset} Setup Performance & Confidence")
    st.caption(f"{asset} • Executed paper trades only. Historical replay and forward paper results are kept separate.")
    st.markdown("""<style>.st-key-btc_perf_nav button,.st-key-eth_perf_nav button{width:100%;min-height:34px;border-radius:8px}.st-key-btc_perf_nav button[kind="primary"],.st-key-eth_perf_nav button[kind="primary"]{background:#12384b;color:#67e8f9;border:1px solid #22d3ee}</style>""",unsafe_allow_html=True)
    timeframe=st.session_state.get(prefix+"_active_tf","ALL")
    with st.container(key=prefix+"_nav"):
        for col,tf in zip(st.columns(1+len(FRAMES)),("ALL",*FRAMES)):
            if col.button(tf,key=prefix+"_nav_"+tf,type="primary" if tf==timeframe else "secondary",use_container_width=True):
                st.session_state[prefix+"_active_tf"]=tf
                st.rerun()
    mode=st.segmented_control("Evidence",["Forward paper","Historical replay"],default="Forward paper",key=prefix+"_evidence") or "Forward paper"
    a,b,c=st.columns(3)
    period=a.selectbox("Report period",["All time","Today","Last 7 days","Last 30 days","Last 90 days","Custom"],key=prefix+"_period")
    zone=b.selectbox("Time zone",["America/Chicago","UTC","Asia/Kolkata"],key=prefix+"_zone")
    now=pd.Timestamp.now(tz=zone)
    target="tp2"
    c.caption("Fixed evaluation target: 2R (TP2)")
    st.caption("Report generated: "+now.strftime("%Y-%m-%d %H:%M:%S %Z"))
    start=end=None
    if period=="Custom":
        dates=st.date_input("Signal date range",value=(now.date()-pd.Timedelta(days=7),now.date()),key=prefix+"_dates")
        if len(dates)!=2: return
        start=pd.Timestamp(dates[0],tz=zone)
        end=pd.Timestamp(dates[1],tz=zone)+pd.DateOffset(days=1)
    elif period=="Today": start=now.normalize()
    elif period!="All time": start=now-pd.Timedelta(days=int(period.split()[1]))
    path=Path(__file__).with_name("data")/f"{asset.lower()}_setup_outcomes.json"
    try:
        raw=json.loads(path.read_text())
        if not isinstance(raw,list): raise ValueError("Expected list")
        required={"setup_id","pair","timeframe","strategy","side","mode","filled","tp1","tp2","tp3","sl","status"}
        if any(not isinstance(x,dict) or not required.issubset(x) for x in raw): raise ValueError("Invalid outcome schema")
        rows=[x for x in raw if x["pair"] in (asset+"USD",asset+"USDT") and x["mode"]==mode and x["timeframe"] in FRAMES]
        if len({x["setup_id"] for x in rows})!=len(rows): raise ValueError("Duplicate setup IDs")
    except FileNotFoundError:
        rows=[]
        st.caption("● Outcome recording not connected · awaiting data")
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
    if timeframe!="ALL": rows=[x for x in rows if x["timeframe"]==timeframe]
    if mode=="Forward paper" and st.checkbox("15-day SMC experiment",value=True,key=prefix+"_experiment"):
        begin=pd.Timestamp("2026-12-06T04:26:00Z"); finish=pd.Timestamp("2026-12-21T04:26:00Z")
        rows=[x for x in rows if x["mode"]=="Forward paper" and pd.notna(timestamp(x.get("signal_close"))) and begin<=timestamp(x["signal_close"])<finish]
        st.caption("Experiment: Dec 5–20 Dallas time; forward paper signals only.")
    # Performance measures executed paper positions only; retain unfilled signals in the collector.
    rows=[x for x in rows if x["filled"] is True]
    direction=st.segmented_control("Trade direction",["ALL","BUY","SHORT"],default="ALL",key=prefix+"_direction") or "ALL"
    if direction!="ALL":
        rows=[x for x in rows if x["side"]==("Long" if direction=="BUY" else "Short")]
    def classify(x):
        if x.get("ambiguous") or (x.get(target) and not x.get("filled")): return "Ambiguous"
        if x["filled"] and x[target]: return "Success"
        if x["filled"] and x["sl"]: return "Failure"
        if x["status"]=="GAP": return "Data gap"
        if x["status"]=="EXPIRED": return "Expired"
        return "Pending"
    rows=[{**x,"Trade result":classify(x)} for x in rows]
    quantity={"BTC":0.1,"ETH":10,"SOL":10,"ZEC":10}.get(asset)
    if quantity is not None:
        for x in rows:
            e=x.get("entry")
            x["Quantity"]=quantity
            x["Leverage"]=10
            x["Notional USD"]=round(quantity*e,2) if isinstance(e,(int,float)) else None
            x["Initial margin USD"]=round(quantity*e/10,2) if isinstance(e,(int,float)) else None
            x["Net P&L USD"]=round(quantity*x["risk"]*x["net_r"],2) if isinstance(x.get("risk"),(int,float)) and isinstance(x.get("net_r"),(int,float)) and x["status"] in ("SL","TP2","TP3","EXPIRED") else None
        realized=[x["Net P&L USD"] for x in rows if x["Net P&L USD"] is not None]
        p1,p2,p3=st.columns(3)
        p1.metric("Paper position",f"{quantity:g} {asset} · 10×")
        p2.metric(f"{timeframe} realized net P&L",f"${sum(realized):,.2f}" if realized else "—")
        p3.metric("Average net P&L",f"${sum(realized)/len(realized):,.2f}" if realized else "—")
        st.caption("Fixed total leveraged quantity per independent paper setup, applied retrospectively to existing records. Fees and slippage included via net R; funding, liquidation and shared capital limits not modeled.")
    st.markdown("#### P&L by timeframe and direction")
    pnl_table=[]
    for tf in (FRAMES if timeframe=="ALL" else (timeframe,)):
        for side in ("Long","Short"):
            if direction!="ALL" and side!=("Long" if direction=="BUY" else "Short"): continue
            g=[x for x in rows if x["timeframe"]==tf and x["side"]==side]
            resolved=[x for x in g if isinstance(x.get("net_r"),(int,float)) and x["status"] in ("SL","TP2","TP3","EXPIRED")]
            rs=[x["net_r"] for x in resolved]
            usd=[x["Net P&L USD"] for x in resolved if x.get("Net P&L USD") is not None]
            pnl_table.append({"Timeframe":tf,"Direction":"BUY" if side=="Long" else "SHORT","Executed":len(g),"Open":sum(x["status"]=="PENDING" for x in g),"Resolved":len(resolved),"Net R":round(sum(rs),3) if rs else None,"Average R":round(sum(rs)/len(rs),3) if rs else None,**({"Net P&L USD":round(sum(usd),2) if usd else None} if quantity is not None else {})})
    st.dataframe(pd.DataFrame(pnl_table),hide_index=True,use_container_width=True)
    st.caption("Realized results only; open trades do not contribute to P&L. USD sizing is defined for BTC, ETH, SOL and ZEC.")
    def pct(a,b): return f"{a/b:.1%}" if b else "—"
    def summarize(g):
        r=[x for x in g if x["filled"] and x["status"] in ("SL","TP2","TP3","EXPIRED")]
        n=len(r)
        counts={k:sum(x["Trade result"]==k for x in g) for k in ("Success","Failure","Pending","Expired","Ambiguous","Data gap")}
        decided=counts["Success"]+counts["Failure"]
        return {"Setups":len(g),**counts,"Success rate":pct(counts["Success"],decided),"Failure rate":pct(counts["Failure"],decided),"Resolved":n,"Entry %":pct(sum(bool(x["filled"]) for x in g),len(g)),**{k.upper()+" %":pct(sum(bool(x[k]) for x in r),n) for k in ("tp1","tp2","tp3","sl")},"Confidence":"Unrated" if n<30 else "Validation required"}
    total=summarize(rows)
    pending=[x for x in rows if x["Trade result"]=="Pending"]
    st.metric("Open paper trades",len(pending))
    with st.expander("Open paper trades",expanded=True):
        if pending:
            st.dataframe(pd.DataFrame([{"Strategy":x["strategy"],"Timeframe":x["timeframe"],"Direction":x["side"],"Entry time":str(timestamp(x.get("filled_at"))),"Entry":x.get("entry"),"SL":x.get("stop"),"TP2":x.get("tp2_price")} for x in pending]),hide_index=True,use_container_width=True)
        else: st.caption("No open executed paper trades match these filters.")
    with st.expander("Strategy leaderboard",expanded=True):
        ranking=[]
        for tf,side,name in sorted({(x["timeframe"],x["side"],x["strategy"]) for x in rows}):
            group=[x for x in rows if (x["timeframe"],x["side"],x["strategy"])==(tf,side,name)]
            resolved=[x["net_r"] for x in group if isinstance(x.get("net_r"),(int,float))]
            wins=sum(v for v in resolved if v>0); losses=-sum(v for v in resolved if v<0)
            ranking.append({"Timeframe":tf,"Direction":"BUY" if side=="Long" else "SHORT","Strategy":name,**summarize(group),"Net R":round(sum(resolved),2) if resolved else None,"Expectancy R":round(sum(resolved)/len(resolved),3) if resolved else None,"Profit factor":round(wins/losses,2) if losses else None,"Net P&L USD":round(sum(x["Net P&L USD"] for x in group if x.get("Net P&L USD") is not None),2) if any(x.get("Net P&L USD") is not None for x in group) else None,"Rank eligible":len(resolved)>=30})
        if ranking:
            board=pd.DataFrame(ranking).sort_values(["Rank eligible","Expectancy R"],ascending=False,na_position="last")
            st.dataframe(board,use_container_width=True,hide_index=True)
            st.caption("Provisional ranking by net expectancy; minimum 30 cost-adjusted outcomes. Not out-of-sample validation.")
        else: st.caption("Awaiting recorded outcomes; no winning strategy established.")
    from html import escape
    decided=total["Success"]+total["Failure"]
    cards=[]
    for label,key,color in (("TOTAL TRADES","Setups","#67e8f9"),("SUCCESSFUL","Success","#34d399"),("FAILED","Failure","#fb7185"),("OPEN TRADES","Pending","#fbbf24")):
        cards.append(f'<article style="--accent:{color}"><small>{label}</small><strong>{escape(str(total[key]))}</strong></article>')
    gauges=[]
    for label,key,color in (("SUCCESS RATE","Success","#34d399"),("FAILURE RATE","Failure","#fb7185")):
        value=100*total[key]/decided if decided else 0
        display=f"{value:.1f}%" if decided else "—"
        gauges.append(f'<article class="gauge" style="--accent:{color}"><small>{label}</small><svg viewBox="0 0 120 120" role="img" aria-label="{label}: {display}"><circle cx="60" cy="60" r="46" fill="none" stroke="#26394a" stroke-width="9"/><circle class="arc" cx="60" cy="60" r="46" fill="none" stroke="{color}" stroke-width="9" pathLength="100" stroke-dasharray="{value} 100" stroke-linecap="round" transform="rotate(-90 60 60)"/><text x="60" y="65" text-anchor="middle" fill="{color}" font-size="22" font-weight="700">{display}</text></svg><small>{decided} decided setups</small></article>')
    st.html("""<style>.btc-perf-terminal{background:#0b1726;border:1px solid #294456;border-radius:14px;padding:14px;color:#e2e8f0;font-family:inherit}.btc-perf-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;font-size:12px;color:#94a3b8}.btc-perf-head b{color:#67e8f9;letter-spacing:.08em}.btc-perf-body{display:grid;grid-template-columns:1fr 1fr;gap:12px}.btc-perf-counts,.btc-perf-gauges{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.btc-perf-terminal article{background:linear-gradient(135deg,#102638,#0c1c2d);border:1px solid #294456;border-radius:10px;padding:12px;min-width:0}.btc-perf-terminal small{display:block;color:#a8b9cc;font-size:11px;letter-spacing:.04em}.btc-perf-terminal strong{display:block;color:var(--accent);font-size:29px;margin-top:5px}.btc-perf-terminal .gauge{text-align:center;display:flex;flex-direction:column;align-items:center;justify-content:center}.btc-perf-terminal svg{width:110px;max-width:100%;height:auto;margin:4px auto}.btc-perf-terminal .arc{animation:btcPerfReveal .7s ease-out}@keyframes btcPerfReveal{from{stroke-dasharray:0 100}}.btc-perf-foot{display:flex;gap:16px;flex-wrap:wrap;margin-top:12px;color:#a8b9cc;font-size:12px}@media(max-width:700px){.btc-perf-body{grid-template-columns:1fr}}@media(prefers-reduced-motion:reduce){.btc-perf-terminal .arc{animation:none}}</style>"""+f'<section class="btc-perf-terminal"><header class="btc-perf-head"><b>OUTCOME INTELLIGENCE</b><span>{escape(timeframe)} · {escape(target.upper())}</span></header><div class="btc-perf-body"><div class="btc-perf-counts">'+''.join(cards)+'</div><div class="btc-perf-gauges">'+''.join(gauges)+f'</div></div><footer class="btc-perf-foot"><span>Expired: {total["Expired"]}</span><span>Ambiguous: {total["Ambiguous"]}</span><span>Confidence: {escape(total["Confidence"])}</span></footer></section>')
    st.caption("Success rate = success / (success + failure). Expired, pending and ambiguous excluded. Result filter affects history only.")
    summary=pd.DataFrame([{"Timeframe":"ALL",**total}]+[{"Timeframe":tf,**summarize([x for x in rows if x["timeframe"]==tf])} for tf in FRAMES if timeframe=="ALL" or tf==timeframe])
    with st.expander("Detailed timeframe comparison & export"):
        st.dataframe(summary,hide_index=True,use_container_width=True)
        st.download_button("Export consolidated summary",summary.to_csv(index=False),f"{asset.lower()}_consolidated_summary.csv")
    with st.expander("Trade history & strategy breakdown"):
        if not rows: st.info("No executed paper trades for the selected filters.")
        else:
            d=pd.DataFrame(rows)
            st.markdown("#### Strategy and direction breakdown")
            st.dataframe(pd.DataFrame([{"Strategy":s,"Direction":side,"Timeframe":tf,**summarize(g.to_dict("records"))} for (s,side,tf),g in d.groupby(["strategy","side","timeframe"])]),hide_index=True)
            st.markdown("#### Recorded outcomes")
            outcome=st.selectbox("Trade history result",["All","Success","Failure","Pending","Expired","Ambiguous","Data gap"],key=prefix+"_result")
            if outcome!="All": d=d[d["Trade result"]==outcome].copy()
            for k in ("signal_close","filled_at","tp1_at","tp2_at","tp3_at","sl_at","resolved_at","expires_at"):
                if k not in d: d[k]=None
                d[k]=d[k].map(lambda x: timestamp(x).tz_convert(zone).isoformat() if pd.notna(timestamp(x)) else None)
            for k in ("reference_entry","entry","stop","tp1_price","tp2_price","tp3_price","exit_price","exit_reason","net_r"):
                if k not in d: d[k]=None
            d=d.sort_values("signal_close",ascending=False,na_position="last")
            first=["signal_close","timeframe","strategy","side","reference_entry","entry","stop","tp2_price","exit_price","exit_reason","Trade result","net_r","filled_at","resolved_at","status","tp1_price","tp3_price","tp1_at","tp2_at","tp3_at","sl_at"]
            if "Net P&L USD" in d: first.insert(11,"Net P&L USD")
            d=d[first+[k for k in d.columns if k not in first]]
            st.dataframe(d,hide_index=True)
            st.download_button(f"Export {asset} outcomes",d.to_csv(index=False),f"{asset.lower()}_outcomes.csv")
    st.caption("TP and SL rates use resolved filled setups; targets and stops may overlap. No calibrated confidence or net expectancy until validated.")
