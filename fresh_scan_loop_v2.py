"""Opt-in fresh scan loop. No activation or production scheduling."""
from copy import deepcopy
from smc_monitor import FRAMES, scan, reconcile_filled
from fresh_worker_adapter_v2 import load_scope, commit_scope, normalize_trade
from fresh_persistence_v2 import persist_scan

def run_scope(conn,asset,tf,frame,contexts,peer,now_epoch, *, config_revision=None):
    checkpoint,rows=load_scope(conn,asset,tf)
    _,last,_=checkpoint
    for row in rows:
        if row.get("market") not in (None,"BINANCE_USDT_M_PERPETUAL"):
            raise ValueError("Unexpected market in futures ledger")
        row["market"]="BINANCE_USDT_M_PERPETUAL"
        row["contract"]=asset+"USDT"
    # Persist verified exit progress before validating entry candle coverage.
    minute=contexts.get("1M")
    if minute is not None:
        before={r["setup_id"]:deepcopy(r) for r in rows}
        reconcile_filled(rows,asset,minute[minute.timestamp+60<=now_epoch],closed_before=now_epoch)
        changed=[normalize_trade(r,asset,tf) for r in rows if before.get(r["setup_id"])!=r]
        if changed:
            persist_scan(conn,asset,tf,checkpoint[2],last,changed,reconcile_only=True)
            checkpoint,rows=load_scope(conn,asset,tf)
            _,last,_=checkpoint
    step=FRAMES[tf]
    data=frame[frame.timestamp+step<=now_epoch].sort_values("timestamp").reset_index(drop=True)
    stamps=[int(t) for t in data.timestamp]
    if any(b-a!=step for a,b in zip(stamps,stamps[1:])):
        raise ValueError("Candle coverage gap or duplicate")
    epochs=[t for t in stamps if t>last]
    if not epochs:
        minute=contexts.get("1M")
        if minute is None:
            raise ValueError("Missing minute reconciliation data")
        before={r["setup_id"]:deepcopy(r) for r in rows}
        reconcile_filled(rows,asset,minute[minute.timestamp+60<=now_epoch],closed_before=now_epoch)
        if any(r.get("coverage_gap") and r.get("status")=="PENDING" and r.get("filled") for r in rows):
            raise ValueError("Unresolved minute coverage gap")
        changed=[normalize_trade(r,asset,tf) for r in rows if before.get(r["setup_id"])!=r]
        if changed:
            persist_scan(conn,asset,tf,checkpoint[2],last,changed,reconcile_only=True)
        return 0
    if epochs[0]!=last+step or stamps.index(epochs[0])<99:
        from altcoin_market_data import checkpoint_history
        data=checkpoint_history(asset+"USDT",step,last,now_epoch,data)
        stamps=[int(t) for t in data.timestamp]
        epochs=[t for t in stamps if t>last]
        if (not epochs or epochs[0]!=last+step or stamps.index(epochs[0])<99
                or any(b-a!=step for a,b in zip(stamps,stamps[1:]))):
            raise ValueError("Missing checkpoint continuity or strategy warmup")
    before={r["setup_id"]:deepcopy(r) for r in rows}
    minute=contexts.get("1M")
    if minute is None:
        raise ValueError("Missing minute reconciliation data")
    for epoch in epochs:
        # Reconcile only through this candle's close, never future candles.
        boundary=epoch+step
        verified=minute[minute.timestamp+60<=boundary]
        reconcile_filled(rows,asset,verified,closed_before=boundary)
        if any(r.get("coverage_gap") and r.get("status")=="PENDING" and r.get("filled") for r in rows):
            raise ValueError("Unresolved minute coverage gap")
        scan(data[data.timestamp<=epoch],asset,tf,rows,"Forward paper",
             contexts=contexts,peer=peer,checkpoint=epoch-step)
        for row in rows:
            row["market"]="BINANCE_USDT_M_PERPETUAL"
            row["contract"]=asset+"USDT"

    # A fill created by the final signal candle can already have a minute exit.
    reconcile_filled(rows,asset,minute,closed_before=now_epoch)
    changed=[r for r in rows if before.get(r["setup_id"])!=r]
    commit_scope(conn,asset,tf,checkpoint,epochs,changed,config_revision=config_revision)
    return len(epochs)
