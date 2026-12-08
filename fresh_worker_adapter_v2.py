"""Fresh worker adapter; no automatic activation or network side effects."""
from copy import deepcopy
import re
from smc_monitor import FRAMES
from fresh_persistence_v2 import persist_scan

ASSETS = frozenset(("BTC","ETH","SOL","ZEC"))
ACTIVE_SCOPES = tuple((asset,tf) for asset in sorted(ASSETS) for tf in FRAMES
                      if (asset,tf)!=("ZEC","1W"))
ENTRY_SCOPES = tuple((asset,tf) for asset,tf in ACTIVE_SCOPES if tf != "1M")

def normalize_trade(row, asset, timeframe):
    if not re.fullmatch(r'[A-Z0-9]{1,30}',asset) or timeframe not in FRAMES or (asset,timeframe)==('ZEC','1W'):
        raise ValueError("Unsupported scope")
    if row.get("pair") != asset+"USD" or row.get("timeframe") != timeframe:
        raise ValueError("Unexpected original venue pair or timeframe")
    if row.get("mode") != "Forward paper":
        raise ValueError("Only forward paper trades are accepted")
    result = deepcopy(row)
    result["asset"] = asset
    result["market"] = "BINANCE_USDT_M_PERPETUAL"
    result["contract"] = asset + "USDT"
    return result

def load_scope(conn, asset, timeframe):
    if not re.fullmatch(r'[A-Z0-9]{1,30}',asset) or timeframe not in FRAMES or (asset,timeframe)==('ZEC','1W'):
        raise ValueError("Unsupported scope")
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("""SELECT activation_epoch,last_closed_epoch,revision
                FROM public.paper_scan_checkpoint_futures_v3
                WHERE asset=%s AND timeframe=%s FOR SHARE""",(asset,timeframe))
            checkpoint=cur.fetchone()
            if checkpoint is None:
                raise RuntimeError("Fresh worker not activated")
            cur.execute("""SELECT payload,revision FROM public.paper_trade_futures_v3
                WHERE asset=%s AND timeframe=%s
                AND (status='PENDING' OR signal_close > %s)""",
                (asset,timeframe,checkpoint[1]+FRAMES[timeframe]))
            rows=[dict(payload,revision=revision) for payload,revision in cur.fetchall()]
    return checkpoint,rows

def commit_scope(conn, asset, timeframe, checkpoint, closed_epochs, changed_rows, *, config_revision=None):
    activation,last,revision=checkpoint
    step=FRAMES[timeframe]
    epochs=list(closed_epochs)
    if not epochs or any(t != last+step*(i+1) for i,t in enumerate(epochs)):
        raise ValueError("Missing or non-contiguous closed candles")
    rows=[normalize_trade(row,asset,timeframe) for row in changed_rows]
    if any(not activation <= int(row["signal_close"]) <= epochs[-1]+step for row in rows):
        raise ValueError("Signal outside activation or closed-candle boundary")
    persist_scan(conn,asset,timeframe,revision,epochs[-1],rows,config_revision=config_revision)
