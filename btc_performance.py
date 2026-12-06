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
    def pct(a,b): return f"{a/b:.1%}" if b else "—"
    def summarize(g):
        r=[x for x in g if x["filled"] and x["status"] in ("SL","TP2","TP3","EXPIRED")]
        n=len(r)
        counts={k:sum(x["Trade result"]==k for x in g) for k in ("Success","Failure","Pending","Expired","Ambiguous","Data gap")}
        decided=counts["Success"]+counts["Failure"]
        return {"Setups":len(g),**counts,"Success rate":pct(counts["Success"],decided),"Failure rate":pct(counts["Failure"],decided),"Resolved":n,"Entry %":pct(sum(bool(x["filled"]) for x in g),len(g)),**{k.upper()+" %":pct(sum(bool(x[k]) for x in r),n) for k in ("tp1","tp2","tp3","sl")},"Confidence":"Unrated" if n<30 else "Validation required"}
    total=summarize(rows)
    st.markdown("#### Outcome Intelligence")
    selected=st.session_state.get(prefix+"_card_result","All")
    for col,(label,key,result) in zip(st.columns(4),[("Total trades","Setups","All"),("Successful","Success","Success"),("Failed","Failure","Failure"),("Open trades","Pending","Pending")]):
        if col.button(f"{label} · {total[key]}",key=prefix+"_card_"+result,type="primary" if selected==result else "secondary",use_container_width=True):
            st.session_state[prefix+"_card_result"]=result
            st.rerun()
    decided=total["Success"]+total["Failure"]
    m1,m2=st.columns(2)
    m1.metric("Success rate",pct(total["Success"],decided))
    m2.metric("Failure rate",pct(total["Failure"],decided))
    st.caption(f"Expired: {total['Expired']} · Ambiguous: {total['Ambiguous']} · Data gap: {total['Data gap']}")
    report=[x for x in rows if selected=="All" or x["Trade result"]==selected]
    st.markdown("#### "+("All executed trades" if selected=="All" else "Open trades" if selected=="Pending" else selected+" trades"))
    if report:
        report_df=pd.DataFrame([{"Strategy":x["strategy"],"Timeframe":x["timeframe"],"Direction":x["side"],"Entry time":timestamp(x.get("filled_at")).tz_convert(zone).isoformat() if pd.notna(timestamp(x.get("filled_at"))) else None,"Entry":x.get("entry"),"SL":x.get("stop"),"TP2":x.get("tp2_price"),"Exit":x.get("exit_price"),"Exit time":timestamp(x.get("resolved_at")).tz_convert(zone).isoformat() if pd.notna(timestamp(x.get("resolved_at"))) else None,"Result":"Open" if x["Trade result"]=="Pending" else x["Trade result"],"Net R":x.get("net_r"),"Net P&L USD":x.get("Net P&L USD")} for x in report])
        st.dataframe(report_df,hide_index=True,use_container_width=True)
        st.download_button("Export selected trades",report_df.to_csv(index=False),f"{asset.lower()}_{selected.lower()}_trades.csv",key=prefix+"_card_export")
    else: st.caption("No executed trades match this selection.")
    st.caption("Success and failure rates exclude open, expired, ambiguous and data-gap trades.")
    with st.expander("Directional strategy research",expanded=True):
        ranking=[]
        for tf,side,name in sorted({(x["timeframe"],x["side"],x["strategy"]) for x in rows}):
            g=[x for x in rows if (x["timeframe"],x["side"],x["strategy"])==(tf,side,name)]
            closed=[x for x in g if x["status"] in ("SL","TP2","TP3","EXPIRED") and isinstance(x.get("net_r"),(int,float))]
            rs=[x["net_r"] for x in closed]
            usd=[x["Net P&L USD"] for x in closed if x.get("Net P&L USD") is not None]
            wins=sum(v for v in rs if v>0); losses=-sum(v for v in rs if v<0)
            ranking.append({"Timeframe":tf,"Direction":"BUY" if side=="Long" else "SHORT","Strategy":name,"Trades":len(g),"Closed":len(rs),"TP":sum(x["Trade result"]=="Success" for x in g),"SL":sum(x["Trade result"]=="Failure" for x in g),"Net P&L USD":round(sum(usd),2) if usd else None,"Net R":round(sum(rs),3) if rs else None,"Expectancy R":round(sum(rs)/len(rs),3) if rs else None,"Profit factor":round(wins/losses,2) if losses else None,"Evidence":"Provisional" if len(rs)>=30 else "Insufficient"})
        if ranking:
            board=pd.DataFrame(ranking)
            eligible=board[(board["Evidence"]=="Provisional") & (board["Expectancy R"]>0)].sort_values("Expectancy R",ascending=False)
            leaders=[]
            for tf in (FRAMES if timeframe=="ALL" else (timeframe,)):
                item={"Timeframe":tf}
                for side in ("BUY","SHORT"):
                    if direction!="ALL" and direction!=side: continue
                    g=eligible[(eligible["Timeframe"]==tf)&(eligible["Direction"]==side)]
                    item["Best "+side]=g.iloc[0]["Strategy"] if not g.empty else "Not established"
                leaders.append(item)
            st.dataframe(pd.DataFrame(leaders),hide_index=True,use_container_width=True)
            st.dataframe(board.sort_values(["Timeframe","Direction","Expectancy R"],ascending=[True,True,False],na_position="last"),hide_index=True,use_container_width=True)
            st.download_button("Export strategy research",board.to_csv(index=False),f"{asset.lower()}_directional_research.csv",key=prefix+"_research_export")
        else: st.caption("Awaiting executed paper trades.")
        st.caption("Best model requires positive net expectancy and at least 30 cost-adjusted closed trades per timeframe and direction. Provisional, not validated.")
