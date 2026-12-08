"""Opt-in diagnostics; no strategy or ledger changes."""
import time
import tracemalloc
import resource
import sys

def measure_cycle(conn, fetch, *, cycle=None):
    if cycle is None:
        from fresh_market_worker_v2 import run_cycle
        cycle=run_cycle
    calls={}
    def counted(step,asset):
        key=f"{asset}:{step}"
        calls[key]=calls.get(key,0)+1
        return fetch(step,asset)
    owned=not tracemalloc.is_tracing()
    if owned:
        tracemalloc.start()
    before=tracemalloc.get_traced_memory()[0]
    start=time.perf_counter()
    try:
        result=cycle(conn,fetch=counted)
        current,peak=tracemalloc.get_traced_memory()
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return result,dict(seconds=time.perf_counter()-start,provider_calls=sum(calls.values()),
            calls_by_scope=calls,python_retained_bytes=current-before,
            python_peak_bytes=peak,process_lifetime_peak_rss_bytes=rss*(1 if sys.platform=="darwin" else 1024))
    finally:
        if owned:
            tracemalloc.stop()
