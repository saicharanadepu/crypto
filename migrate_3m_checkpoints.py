"""Run with the paper worker stopped; preserves all existing rows."""
import os
import time
import psycopg
from btc_reversal import candles
from fresh_worker_adapter_v2 import ASSETS

def main():
    if os.environ.get("PAPER_LEDGER_3M_MIGRATE") != "approved":
        raise RuntimeError("3M migration not approved")
    now = int(time.time())
    checkpoints = []
    for asset in sorted(ASSETS):
        data = candles(180, asset)
        data = data[data.timestamp + 180 <= now]
        if len(data) < 100 or not data.timestamp.diff().dropna().eq(180).all():
            raise ValueError(f"Invalid 3M history: {asset}")
        last = int(data.timestamp.iloc[-1])
        if now - last > 360:
            raise ValueError(f"Stale 3M history: {asset}")
        checkpoints.append((asset, "3M", last, last))
    with psycopg.connect(os.environ["PAPER_LEDGER_WRITE_DSN"], connect_timeout=10) as conn:
        with conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(824731905221)")
            conn.execute("LOCK TABLE public.paper_scan_checkpoint_fresh_v2, public.paper_trade_fresh_v2 IN SHARE ROW EXCLUSIVE MODE")
            for table in ("paper_scan_checkpoint_fresh_v2", "paper_trade_fresh_v2"):
                conn.execute(f"ALTER TABLE public.{table} DROP CONSTRAINT IF EXISTS {table}_timeframe_check")
                conn.execute(f"ALTER TABLE public.{table} ADD CONSTRAINT {table}_timeframe_check CHECK (timeframe IN ('1M','3M','5M','15M','30M','1H','4H','6H','12H','1D','1W'))")
            with conn.cursor() as cur:
                cur.executemany("INSERT INTO public.paper_scan_checkpoint_fresh_v2 (asset,timeframe,activation_epoch,last_closed_epoch) VALUES (%s,%s,%s,%s) ON CONFLICT (asset,timeframe) DO NOTHING", checkpoints)
    print("3M checkpoints ready; existing trades preserved")

if __name__ == "__main__":
    main()
