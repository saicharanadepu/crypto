"""Offline adapter for every registered SMC model and adaptive confirmation.
Call with historical frames supplied by the caller; never fetch market data.
"""
import pandas as pd
from btc_reversal import MODELS, detect
from adaptive_smc_rsi import confirmations, VARIANTS
from smc_strategy_registry import strategy_id

def registry():
    return tuple(dict(model=m,variant=v,configuration_id=f'{strategy_id(m)}:{v}') for m in MODELS for v in ('Baseline',*VARIANTS))
from liquidity_exits import plan_exits

def scan_offline(bars, *, step, signal_close, daily=None, weekly=None, htf_aligned=False):
    if step<=0: raise ValueError("Invalid timeframe")
    d=bars.copy()
    d["close_time"]=d.timestamp+step
    d=d.loc[d.close_time<=signal_close].sort_values("timestamp").reset_index(drop=True)
    if d.empty: return []
    rows=[]
    configs={(r['model'],r['variant']):r['configuration_id'] for r in registry()}
    filters={side:confirmations(d,side,htf_aligned.get(side,False) if isinstance(htf_aligned,dict) else htf_aligned) for side in (1,-1)}
    for model in MODELS:
        for side in (1,-1):
            out=detect(d,side,model)
            if "Reference entry" not in out: continue
            stamp=pd.to_datetime(out.get("Signal UTC"),utc=True,errors="coerce")
            if pd.isna(stamp) or int(stamp.timestamp())+step!=signal_close: continue
            zones=[]
            for key in ("OB zone","FVG zone"):
                value=out.get(key)
                if isinstance(value,(list,tuple)) and len(value)==2:
                    zones.append(tuple(sorted(map(float,value))))
            plan=plan_exits(d,float(out["Reference entry"]),side,float(out["Stop"]),
                            signal_close=signal_close,daily=daily,weekly=weekly,zones=zones)
            for variant in ("Baseline",*filters[side]):
                rows.append(dict(configuration_id=configs[(model,variant)],model=model,variant=variant,side="Long" if side==1 else "Short",
                                 signal_close=signal_close,**plan))
    return rows

def render_offline(rows):
    """Standalone Streamlit panel; no production navigation or ledger writes."""
    import streamlit as st
    st.subheader("Liquidity & Structural Exit Intelligence — Offline")
    st.caption("Historical inputs only. No live orders or simulated fills.")
    accepted=[r for r in rows if r["accepted"]]
    st.metric("Accepted setups",len(accepted))
    st.metric("Rejected setups",len(rows)-len(accepted))
    records=[]
    for r in rows:
        record={k:r.get(k) for k in ("configuration_id","model","variant","side","accepted","reason","entry","stop","atr")}
        for i,t in enumerate(r.get("targets",[]),1):
            record.update({f"TP{i}":t["price"],f"TP{i} pool":t["kind"],f"TP{i} net R":t["net_rr"]})
        records.append(record)
    st.dataframe(pd.DataFrame(records),use_container_width=True)
    for i,r in enumerate(accepted):
        with st.expander(f"{r['model']} / {r['variant']} / {r['side']} / {i+1}"):
            st.dataframe(pd.DataFrame(r["pools"]),use_container_width=True)
    st.caption("Performance statistics require a separately validated execution replay.")
