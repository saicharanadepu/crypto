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
    cycle_now=int(clock())
    def fixed_clock():
        return cycle_now
    original_fetch=fetch
    reference_cache={}
    def fetch(step,asset):
        if asset!="BTC":
            return original_fetch(step,asset)
        if step not in reference_cache:
            reference_cache[step]=original_fetch(step,asset)
        return reference_cache[step].copy(deep=True)
    from futures_config_worker_gate import enabled_contracts, exit_only_scopes
    group=os.environ.get('PAPER_HOST_GROUP','all')
    if group in ('altcoins','all'):
        with conn.transaction():
            enabled=enabled_contracts(conn)
            exits=exit_only_scopes(conn)
    else:
        enabled,exits={},()
    from futures_altcoin_registry import batches
    results,failures={},{}
    if group!='altcoins':
        r,f=_run_selected(conn,fetch,fixed_clock,group,{},())
        results.update(r); failures.update(f)
    assets=sorted({s[:-4] for s in enabled}|{a for a,t in exits})
    for batch in batches(assets,2):
        r,f=_run_selected(conn,fetch,fixed_clock,'altcoins',{s:v for s,v in enabled.items() if s[:-4] in batch},tuple((a,t) for a,t in exits if a in batch))
        results.update(r); failures.update(f)
    return results,failures

def _run_selected(conn,fetch,clock,group,enabled,exits):
    groups={"btc_eth":{"BTC","ETH"},"gold_zec":{"ZEC"},"altcoins":set(),"all":{"BTC","ETH","ZEC"}}
    selected=groups[group]
    exit_scopes=tuple((a,t) for a,t in ACTIVE_SCOPES if a in selected)
    entry_scopes=tuple((a,t) for a,t in ENTRY_SCOPES if a in selected)
    if group=="altcoins":
        entry_scopes=tuple((s[:-4],t) for s in sorted(enabled) for t in FRAMES if t!="1M")
        exit_scopes=tuple(sorted(set(entry_scopes)|set(exits)))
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
                if group=="altcoins" and (asset,tf) in entry_scopes and (asset,tf) not in exits:
                    with conn.transaction():
                        with conn.cursor() as cur:
                            cur.execute("SELECT 1 FROM public.paper_scan_checkpoint_futures_v3 WHERE asset=%s AND timeframe=%s",(asset,tf))
                            if cur.fetchone() is None:
                                continue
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
        if (asset,tf) not in cache or (asset,"1M") not in cache:
            continue
        if (asset,tf) in failures:
            continue
        contexts={k:v for (a,k),v in cache.items() if a==asset}
        required={k for a,k in entry_scopes if a==asset and FRAMES[k]>FRAMES[tf]}
        peer=cache.get(("ETH" if asset=="BTC" else "BTC",tf))
        if not required.issubset(contexts) or peer is None:
            failures[asset,tf]="Missing strategy context"
            continue
        try:
            if group=="altcoins":
                from futures_checkpoint_init import initialize, resume_if_needed
                with conn.transaction():
                    with conn.cursor() as cur:
                        cur.execute("SELECT 1 FROM public.paper_scan_checkpoint_futures_v3 WHERE asset=%s AND timeframe=%s",(asset,tf))
                        missing=cur.fetchone() is None
                    if missing:
                        initialize(conn,asset,tf,cache[asset,tf],now_epoch=now,config_revision=enabled[asset+"USDT"][0])
                if missing or resume_if_needed(conn,asset,tf,cache[asset,tf],now,enabled[asset+'USDT'][0]):
                    results[asset,tf]=0
                    continue
            results[asset,tf]=run_scope(conn,asset,tf,cache[asset,tf],contexts,peer,now,config_revision=enabled.get(asset+"USDT",(None,None))[0])
        except Exception as exc:
            failures[asset,tf]=type(exc).__name__
    return results,failures
