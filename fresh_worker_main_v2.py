"""Persistent paper-only worker. Activation is deliberately separate."""
import os
import time
import logging
import psycopg
from fresh_market_worker_v2 import run_cycle
from fresh_worker_adapter_v2 import ACTIVE_SCOPES

def main():
    logging.basicConfig(level=logging.INFO)
    if os.environ.get("PAPER_LEDGER_SOURCE")!="fresh":
        raise RuntimeError("Fresh worker activation not enabled")
    dsn=os.environ["PAPER_LEDGER_WRITE_DSN"]
    while True:
        started=time.monotonic()
        try:
            with psycopg.connect(dsn,autocommit=True,connect_timeout=10) as conn:
                scopes=set(conn.execute("SELECT asset,timeframe FROM public.paper_scan_checkpoint_futures_v3").fetchall())
                if not {scope for scope in ACTIVE_SCOPES if scope[0] != "SOL"}.issubset(scopes):
                    raise RuntimeError("Fresh checkpoints not initialized")
                results,failures=run_cycle(conn)
                logging.info("Completed scopes=%d failures=%s",len(results),failures)
        except Exception as exc:
            logging.error("Worker cycle failed: %s",type(exc).__name__)
        time.sleep(max(1,60-(time.monotonic()-started)))

if __name__=="__main__":
    main()
