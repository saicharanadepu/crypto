import json, math, time
from pathlib import Path
import pandas as pd
import streamlit as st
from altcoin_asset_intelligence import universe

def render():
    st.subheader("Altcoin Performance")
    st.caption("Forward paper trades only · 10 USDT normalized notional · no real execution")
    records=[]; errors=[]; coverage=0
    import os
    from dashboard_ledger_router_v2 import read_records
    symbols=("BTC","ETH","SOL","ZEC") if os.environ.get("PAPER_LEDGER_SOURCE")=="fresh" else universe()
    for symbol in symbols:
        try:
            rows=list(read_records(symbol))
            if not isinstance(rows,list): raise ValueError("Invalid ledger")
            coverage+=1
            seen=set()
            for r in rows:
                if r.get("mode")!="Forward paper" or not r.get("filled") or not r.get("setup_id") or r["setup_id"] in seen: continue
                seen.add(r["setup_id"])
                entry=float(r.get("entry") or 0)
                if not math.isfinite(entry) or entry<=0: continue
                status=r.get("status")
                x=r.get("exit_price")
                closed=status in ("TP2","SL","EXPIRED") and x is not None and r.get("resolved_at") is not None
                gross=net=None
                if closed:
                    x=float(x)
                    if not math.isfinite(x) or x<=0: closed=False
                    else:
                        gross=(1 if r.get("side")=="Long" else -1)*(x-entry)*10/entry
                        net=gross-.001*(entry+x)*10/entry
                strategy=str(r.get("strategy","Unknown"))
                records.append(dict(Coin=symbol,Strategy=strategy,Family="Dow" if strategy.startswith("DOW") else "SMC" if strategy.startswith("SMC") else "Other",Timeframe=r.get("timeframe"),Side=r.get("side"),Status=status,Closed=closed,Open=status=="PENDING",Gross=gross,Net=net,Resolved=r.get("resolved_at"),Filled=r.get("filled_at"),Setup=r["setup_id"]))
        except FileNotFoundError: continue
        except Exception as e: errors.append(symbol+": "+type(e).__name__)
    st.caption(f"Ledger coverage: {coverage}/{len(symbols)} configured coins")
    if errors:
        st.warning("Ledger coverage incomplete; statistics withheld: "+"; ".join(errors[:10]))
        return
    if not records:
        st.info("No verified filled paper trades published yet.")
        return
    d=pd.DataFrame(records)
    a,b,c,e=st.columns(4)
    period=a.selectbox("Period",["Lifetime","Daily","Weekly","15 days","Monthly"])
    coin=b.selectbox("Coin",["All"]+sorted(d.Coin.unique()))
    family=c.selectbox("Family",["All","SMC","Dow","Other"])
    side=e.selectbox("Direction",["All","Long","Short"])
    frames=st.multiselect("Timeframes",["1M","5M","15M","30M","1H","4H","6H","12H","1D","1W"],default=["1M","5M","15M","30M","1H","4H","6H","12H","1D","1W"])
    d=d[d.Timeframe.isin(frames)]
    for col,value in [("Coin",coin),("Family",family),("Side",side)]:
        if value!="All": d=d[d[col]==value]
    days={"Daily":1,"Weekly":7,"15 days":15,"Monthly":30}.get(period)
    if days: d=d[(pd.to_numeric(d.Resolved,errors="coerce").fillna(pd.to_numeric(d.Filled,errors="coerce"))>=time.time()-days*86400)]
    def stats(g):
        q=g[g.Closed].sort_values("Resolved")
        p=q.Net.astype(float)
        wins=int((p>0).sum()); losses=int((p<0).sum())
        equity=pd.concat([pd.Series([0.]),p.cumsum().reset_index(drop=True)],ignore_index=True)
        loss=-p[p<0].sum()
        return {"Executed":len(g),"Open":int(g.Open.sum()),"Closed":len(q),"TP":int((q.Status=="TP2").sum()),"SL":int((q.Status=="SL").sum()),"Wins":wins,"Losses":losses,"Win rate %":round(100*wins/len(q),2) if len(q) else None,"Gross USDT":round(q.Gross.sum(),4) if len(q) else None,"Net USDT":round(p.sum(),4) if len(q) else None,"Profit factor":round(p[p>0].sum()/loss,3) if loss else None,"Max drawdown USDT":round((equity.cummax()-equity).max(),4) if len(q) else None}
    s=stats(d)
    for cols,keys in [(st.columns(3),["Executed","Open","Closed"]),(st.columns(3),["Win rate %","Net USDT","Profit factor"])]:
        for col,key in zip(cols,keys): col.metric(key,s[key] if s[key] is not None else "—")
    st.caption("Net estimates include modeled 0.1% fees per side; stored execution prices already include modeled slippage. Open P&L excluded. Periods are rolling windows; drawdown uses realized equity.")
    for title,keys in [("Coin leaderboard",["Coin"]),("Strategy performance",["Coin","Family","Strategy"]),("Timeframe and direction",["Timeframe","Side"])]:
        st.markdown("**"+title+"**")
        rows=[]
        for key,g in d.groupby(keys[0] if len(keys)==1 else keys):
            rows.append(dict(zip(keys,key if isinstance(key,tuple) else (key,)),**stats(g)))
        if rows: st.dataframe(pd.DataFrame(rows).sort_values("Net USDT",ascending=False,na_position="last"),hide_index=True,use_container_width=True)
        else: st.caption("No matching records")
    with st.expander("Individual paper trade records"):
        st.dataframe(d,hide_index=True,use_container_width=True)
        st.download_button("Download filtered trades CSV",d.to_csv(index=False),"altcoin_performance.csv","text/csv")
