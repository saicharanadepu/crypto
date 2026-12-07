"""Explicit shadow runtime; no production scheduler or live order execution."""
from candle_cache_v2 import CoverageGap
from trade_db_v2 import read_trade, update_trade, RevisionConflict
from trade_lifecycle_v2 import apply_closed_bar, FRAMES
from dashboard_state_v2 import read_snapshot

def reconcile_trade(conn, cache, setup_id, venue, symbol, end, fetch, now):
    """Replay contiguous closed strategy candles from the exact original venue.
    Caller supplies trusted venue mapping and an exclusive closed-candle boundary.
    """
    if end>now:
        raise ValueError("Cannot reconcile future candles")
    record=read_trade(conn,setup_id)
    if record is None:
        raise KeyError(setup_id)
    row,revision=record
    if row["status"]!="PENDING":
        return row
    step=FRAMES[row["timeframe"]]
    start=max(row["signal_close"],row.get("last_bar",row["signal_close"]-step)+step)
    if end<=start:
        return row
    if (end-start)%step:
        raise CoverageGap("Misaligned reconciliation boundary")
    while start<end and row["status"]=="PENDING":
        stop=min(end,start+step*cache.max_bars)
        bars=cache.recover(venue,symbol,step,start,stop,fetch,now)
        for bar in bars:
            result=apply_closed_bar(row,bar)
            if result!=row:
                revision=update_trade(conn,result,revision)
                row=result
            if row["status"]!="PENDING":
                break
        start=stop
    return row

def dashboard(conn,asset,timeframe=None):
    return read_snapshot(conn,asset,timeframe)
