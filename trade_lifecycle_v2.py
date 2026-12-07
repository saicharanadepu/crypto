"""Shadow lifecycle adapter. No production writes or external connections."""
from copy import deepcopy
from smc_monitor import advance, FRAMES

def apply_closed_bar(trade, bar):
    """Return a new state using the existing execution rules.
    Caller must supply a validated, closed candle from the trade's venue.
    """
    result = deepcopy(trade)
    if result.get("status") != "PENDING":
        return result
    advance(result, bar, FRAMES[result["timeframe"]])
    return result

def active_key(trade, asset):
    """Preserve existing one-pending-strategy policy across directions."""
    if trade.get("mode") != "Forward paper" or trade.get("status") != "PENDING":
        return None
    return (asset, trade["timeframe"], trade["strategy"].split(" ", 1)[0])

def audit_trades(asset, trades):
    ids, active, duplicates, conflicts = set(), set(), [], []
    for trade in trades:
        key = trade["setup_id"]
        if key in ids:
            duplicates.append(key)
        ids.add(key)
        slot = active_key(trade, asset)
        if slot is not None:
            if slot in active:
                conflicts.append(slot)
            active.add(slot)
    return {"rows": len(trades), "duplicate_ids": duplicates,
            "active_conflicts": conflicts}
