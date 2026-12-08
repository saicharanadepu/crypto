"""Opt-in supervised V2 runner. Starts only with explicit Railway approval."""
import os
import signal
import time
import psycopg
from fresh_market_worker_v2 import run_cycle

RUNNING = True
LOCK_KEY = 824731905221

def stop(*_):
    global RUNNING
    RUNNING = False

def main():
    if os.environ.get("PAPER_LEDGER_RUN") != "approved":
        raise RuntimeError("Set PAPER_LEDGER_RUN=approved only after checkpoint and credential verification")
    group = os.environ.get("PAPER_HOST_GROUP", "all")
    group_keys = {"btc_eth": LOCK_KEY+1, "gold_zec": LOCK_KEY+2, "altcoins": LOCK_KEY+3}
    if group != "all" and group not in group_keys:
        raise RuntimeError("Unknown worker group")
    dsn = os.environ["PAPER_LEDGER_WRITE_DSN"]
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    with psycopg.connect(dsn, connect_timeout=10, autocommit=True) as conn:
        lock_function = "pg_try_advisory_lock" if group == "all" else "pg_try_advisory_lock_shared"
        if not conn.execute(f"SELECT {lock_function}(%s)", (LOCK_KEY,)).fetchone()[0]:
            raise RuntimeError("Another V2 worker already holds the singleton lock")
        if group != "all" and not conn.execute("SELECT pg_try_advisory_lock(%s)", (group_keys[group],)).fetchone()[0]:
            raise RuntimeError("Another worker holds this group lock")
        try:
            print(f"V2 worker started; group={group}", flush=True)
            while RUNNING:
                started = time.monotonic()
                try:
                    if os.environ.get("PAPER_PROFILE") == "1":
                        import json
                        from worker_performance import measure_cycle
                        from btc_reversal import candles
                        (results, failures), metrics = measure_cycle(conn, candles)
                        print("V2 performance "+json.dumps(metrics,sort_keys=True),flush=True)
                    else:
                        results, failures = run_cycle(conn)
                    processed = sum(results.values())
                    print(f"V2 cycle complete scopes={len(results)} candles={processed} failures={len(failures)}", flush=True)
                    for (asset, tf), reason in failures.items():
                        print(f"V2 scope warning {asset} {tf}: {reason}", flush=True)
                except Exception as exc:
                    conn.rollback()
                    print(f"V2 cycle failed: {type(exc).__name__}: {exc}", flush=True)
                remaining = max(1, 60 - (time.monotonic() - started))
                deadline = time.monotonic() + remaining
                while RUNNING and time.monotonic() < deadline:
                    time.sleep(min(1, deadline - time.monotonic()))
        finally:
            if group != "all":
                conn.execute("SELECT pg_advisory_unlock(%s)", (group_keys[group],))
            unlock_function = "pg_advisory_unlock" if group == "all" else "pg_advisory_unlock_shared"
            conn.execute(f"SELECT {unlock_function}(%s)", (LOCK_KEY,))
            print("V2 worker stopped; singleton lock released", flush=True)

if __name__ == "__main__":
    main()
