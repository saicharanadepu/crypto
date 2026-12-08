"""Explicitly invoked fresh worker cycle; no scheduling or activation."""
import time
import os
from btc_reversal import candles
from smc_monitor import FRAMES, reconcile_filled
from copy import deepcopy
from fresh_worker_adapter_v2 import load_scope, normalize_trade
from fresh_persistence_v2 import persist_scan
from fresh_worker_adapter_v2 import ACTIVE_SCOPES, ENTRY_SCOPES
from fresh_scan_loop_v2 import run_scope

def run_cycle(conn, fetch=candles, clock=time.time):
    groups={"btc_eth":{"BTC","ETH"},"gold_zec":{"ZEC"},"altcoins":{"SOL"},"all":{"BTC","ETH","SOL","ZEC"}}
    selected=groups[os.environ.get("PAPER_HOST_GROUP","all")]
    exit_scopes=tuple((a,t) for a,t in ACTIVE_SCOPES if a in selected)
    entry_scopes=tuple((a,t) for a,t in ENTRY_SCOPES if a in selected)
    context_scopes=set(entry_scopes)|{("ETH" if a=="BTC" else "BTC",t) for a,t in entry_scopes}
    now=int(clock())
    cache={}
    failures={}
    # Exit-only pass before fetching higher timeframe or peer context.
    for asset in sorted({a for a,_ in exit_scopes}):
        try:
            minute=fetch(60,asset)
            minute=minute[minute.timestamp+60<=now].sort_values("timestamp").drop_duplicates("timestamp")
            cache[asset,"1M"]=minute
        except Exception as exc:
            failures[asset,"1M"]=type(exc).__name__
            continue
        for a,tf in exit_scopes:
            if a!=asset:
                continue
            try:
                checkpoint,rows=load_scope(conn,asset,tf)
                before={r["setup_id"]:deepcopy(r) for r in rows}
                reconcile_filled(rows,asset,minute,closed_before=now)
                changed=[normalize_trade(r,asset,tf) for r in rows if before.get(r["setup_id"])!=r]
                if changed:
                    persist_scan(conn,asset,tf,checkpoint[2],checkpoint[1],changed,reconcile_only=True)
            except Exception as exc:
                failures[asset,tf]="Exit reconciliation: "+type(exc).__name__
    for asset,tf in sorted(context_scopes):
        try:
            step=FRAMES[tf]
            data=cache.get((asset,tf))
            if data is None:
                data=fetch(step,asset)
            data=data[data.timestamp+step<=now].reset_index(drop=True)
            if len(data)<100 or not data.timestamp.diff().dropna().eq(step).all():
                raise ValueError("Insufficient contiguous closed candles")
            if now-int(data.timestamp.iloc[-1])>2*step:
                raise ValueError("Stale market data")
            cache[asset,tf]=data
        except Exception as exc:
            failures[asset,tf]=type(exc).__name__
    results={}
    for asset,tf in entry_scopes:
        if (asset,tf) not in cache:
            continue
        contexts={k:v for (a,k),v in cache.items() if a==asset}
        required={k for a,k in ACTIVE_SCOPES if a==asset and FRAMES[k]>FRAMES[tf]}
        peer=cache.get(("ETH" if asset=="BTC" else "BTC",tf))
        if not required.issubset(contexts) or peer is None:
            failures[asset,tf]="Missing strategy context"
            continue
        try:
            results[asset,tf]=run_scope(conn,asset,tf,cache[asset,tf],contexts,peer,now)
        except Exception as exc:
            failures[asset,tf]=type(exc).__name__
    return results,failures
