import os
import time
import psycopg

def main():
    from fresh_market_worker_v2 import candles, FRAMES, ACTIVE_SCOPES
    if os.environ.get("PAPER_LEDGER_INITIALIZE") != "approved":
        raise RuntimeError("Initialization not approved")
    now = int(time.time())
    checkpoints = []
    for asset, tf in ACTIVE_SCOPES:
        step = FRAMES[tf]
        data = candles(step, asset)
        data = data[data.timestamp + step <= now]
        if len(data) < 100 or not data.timestamp.diff().dropna().eq(step).all():
            raise ValueError(f"Invalid candle coverage: {asset} {tf}")
        last = int(data.timestamp.iloc[-1])
        if now - last > 2 * step:
            raise ValueError(f"Stale candles: {asset} {tf}")
        checkpoints.append((asset, tf, last, last))
    with psycopg.connect(os.environ["PAPER_LEDGER_WRITE_DSN"], connect_timeout=10) as conn:
        initialize(conn, checkpoints)
    print(f"Initialized {len(checkpoints)} checkpoints; snapshot epoch={now}", flush=True)

def initialize(conn, checkpoints):
    with conn.transaction():
        conn.execute("LOCK TABLE public.paper_scan_checkpoint_fresh_v2, public.paper_trade_fresh_v2 IN SHARE ROW EXCLUSIVE MODE")
        for table in ("paper_scan_checkpoint_fresh_v2", "paper_trade_fresh_v2"):
            if conn.execute("SELECT count(*) FROM public." + table).fetchone()[0]:
                raise RuntimeError("Fresh ledger already initialized; refusing reset")
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO public.paper_scan_checkpoint_fresh_v2 (asset,timeframe,activation_epoch,last_closed_epoch) VALUES (%s,%s,%s,%s)", checkpoints)

if __name__ == "__main__":
    main()
