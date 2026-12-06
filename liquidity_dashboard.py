"""Candle-derived liquidity estimates and paper cohort statistics."""
import pandas as pd

def pools(frame, step, contexts):
    d=frame.sort_values("timestamp").reset_index(drop=True)
    if len(d)<20: return []
    price=float(d.close.iloc[-1])
    atr=float((d.high-d.low).tail(14).mean())
    result=[]
    for side,col in (("BSL","high"),("SSL","low")):
        sign=1 if side=="BSL" else -1
        v=list(d[col])
        piv=[(i,float(v[i])) for i in range(2,len(v)-2) if all(sign*(v[i]-v[j])>=0 for j in range(i-2,i+3) if j!=i) and any(sign*(v[i]-v[j])>0 for j in range(i-2,i+3) if j!=i)]
        for i,p in piv:
            equal=any(j<i and abs(q-p)<=.15*atr for j,q in piv)
            swept=any(sign*(x-p)>=0 for x in v[i+1:])
            result.append(dict(side=side,level=p,kind="Equal highs/lows" if equal else "Swing",status="Swept" if swept else "Unswept",distance_pct=100*abs(p-price)/price))
        for tf,seconds in (("1D",86400),("1W",604800)):
            f=contexts.get(tf)
            if f is None or f.empty: continue
            f=f[f.timestamp+seconds<=int(d.timestamp.iloc[-1])+step]
            if f.empty: continue
            row=f.iloc[-1]; p=float(row[col]); end=int(row.timestamp)+seconds
            later=d[d.timestamp>=end]
            hit=any(sign*(x-p)>=0 for x in later[col])
            covered=int(d.timestamp.iloc[0])<=end and d.timestamp.diff().dropna().eq(step).all()
            result.append(dict(side=side,level=p,kind="Previous "+tf,status="Swept" if hit else "Unswept" if covered else "Unknown",distance_pct=100*abs(p-price)/price))
    return result

def render_liquidity(frame,step,contexts,records,selected):
    import streamlit as st
    st.markdown("**Liquidity intelligence · "+selected+"**")
    st.caption("Candle-derived estimates, not exchange liquidation orders or calibrated predictions.")
    rows=pools(frame,step,contexts)
    if rows:
        df=pd.DataFrame(rows)
        price=float(frame.close.iloc[-1])
        live=df[(df.status=="Unswept") & (((df.side=="BSL") & (df.level>price)) | ((df.side=="SSL") & (df.level<price)))].sort_values("distance_pct")
        cols=st.columns(2)
        nearest={}
        for col,side in zip(cols,("BSL","SSL")):
            x=live[live.side==side]
            if not x.empty:
                a=x.iloc[0]; nearest[side]=a.distance_pct
                col.metric("Nearest "+side,f"{a.level:,.4f}",f"{a.distance_pct:.2f}% away",delta_color="off")
            else: col.metric("Nearest "+side,"Unknown")
        if len(nearest)==2:
            side=min(nearest,key=nearest.get)
            st.caption("Nearest-pool bias: "+side+" · low confidence heuristic based only on distance; not a sweep probability.")
        else: st.caption("Sweep direction: insufficient two-sided evidence.")
        if not live.empty:
            chart=live.head(30).copy()
            chart["pool"]=chart.side+" "+chart.level.map(lambda x:f"{x:,.4f}")
            chart["proximity"]=1/(1+chart.distance_pct)
            st.bar_chart(chart,x="pool",y="proximity",color="side",horizontal=True)
        with st.expander("All liquidity pools · swept / unswept / unknown"):
            st.dataframe(df,use_container_width=True)
    st.markdown("**Forward paper performance · execution cohorts**")
    groups={}
    for r in records:
        if r.get("mode")!="Forward paper": continue
        sid=str(r.get("strategy","")).split(" ",1)[0]
        cohort="C · Liquidity" if r.get("version")=="liquidity-v1" else "B · Adaptive fixed" if ":" in sid else "A · Baseline fixed"
        groups.setdefault(cohort,[]).append(r)
    stats=[]
    for cohort,rs in sorted(groups.items()):
        closed=[r for r in rs if isinstance(r.get("net_r"),(int,float))]
        values=[r["net_r"] for r in sorted(closed,key=lambda r:r.get("resolved_at",0))]
        gains=sum(v for v in values if v>0); losses=-sum(v for v in values if v<0)
        equity=peak=dd=0
        for v in values:
            equity+=v; peak=max(peak,equity); dd=max(dd,peak-equity)
        stats.append(dict(cohort=cohort,closed=len(values),open=sum(r.get("status")=="PENDING" and r.get("filled") is True for r in rs),win_pct=100*sum(v>0 for v in values)/len(values) if values else None,net_R=sum(values) if values else None,expectancy_R=sum(values)/len(values) if values else None,profit_factor=gains/losses if losses else None,drawdown_R=dd if values else None))
    if stats: st.dataframe(pd.DataFrame(stats),use_container_width=True)
    else: st.caption("No recorded forward paper trades yet.")
    st.caption("Aggregate R is not portfolio P&L; overlapping trades and unequal cohort start dates limit comparisons.")
