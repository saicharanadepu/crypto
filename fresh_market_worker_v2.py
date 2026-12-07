"""Explicitly invoked fresh worker cycle; no scheduling or activation."""
import time
from btc_reversal import candles
from smc_monitor import FRAMES
from fresh_worker_adapter_v2 import ACTIVE_SCOPES
from fresh_scan_loop_v2 import run_scope

def run_cycle(conn, fetch=candles, clock=time.time):
    now=int(clock())
    cache={}
    failures={}
    for asset,tf in ACTIVE_SCOPES:
        try:
            step=FRAMES[tf]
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
    for asset,tf in ACTIVE_SCOPES:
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
