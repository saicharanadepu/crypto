"""Initialize new futures scopes only; never reset existing checkpoints."""
import os
import time
from smc_monitor import FRAMES

def initialize(conn, asset, timeframe, frame, *, now_epoch=None, config_revision=None):
    if os.environ.get("PAPER_FUTURES_INIT") != "approved":
        raise RuntimeError("Futures checkpoint initialization not approved")
    step=FRAMES[timeframe]
    now=int(time.time()) if now_epoch is None else int(now_epoch)
    stamps=sorted(int(t) for t in frame.timestamp if t+step<=now)
    if len(stamps)<100 or any(b-a!=step for a,b in zip(stamps,stamps[1:])):
        raise ValueError("Insufficient contiguous closed candle history")
    last=stamps[-1]
    if not 0<=now-last-step<step:
        raise ValueError("Latest closed candle missing")
    with conn.transaction():
        with conn.cursor() as cur:
            if config_revision is not None:
                from futures_config_worker_gate import require_entry_permission
                require_entry_permission(cur,asset,config_revision,now)
            cur.execute("""INSERT INTO public.paper_scan_checkpoint_futures_v3
                (asset,timeframe,activation_epoch,last_closed_epoch)
                VALUES (%s,%s,%s,%s)
                ON CONFLICT (asset,timeframe) DO NOTHING
                RETURNING asset""",(asset,timeframe,last,last))
            return cur.fetchone() is not None
