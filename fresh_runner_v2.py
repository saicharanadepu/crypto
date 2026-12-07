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
    dsn = os.environ["PAPER_LEDGER_WRITE_DSN"]
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    with psycopg.connect(dsn, connect_timeout=10, autocommit=True) as conn:
        if not conn.execute("SELECT pg_try_advisory_lock(%s)", (LOCK_KEY,)).fetchone()[0]:
            raise RuntimeError("Another V2 worker already holds the singleton lock")
        try:
            print("V2 worker started; singleton lock acquired", flush=True)
            while RUNNING:
                started = time.monotonic()
                try:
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
            conn.execute("SELECT pg_advisory_unlock(%s)", (LOCK_KEY,))
            print("V2 worker stopped; singleton lock released", flush=True)

if __name__ == "__main__":
    main()
