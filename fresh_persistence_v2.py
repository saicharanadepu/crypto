"""Fresh V2 persistence. Caller supplies a dedicated PostgreSQL connection."""
import json

class StaleCheckpoint(RuntimeError):
    pass

def persist_scan(conn, asset, timeframe, expected_revision, next_closed, trades, *, reconcile_only=False, config_revision=None):
    """Commit one scan atomically; roll back all changes on any conflict."""
    with conn.transaction():
        with conn.cursor() as cur:
            if asset not in ("BTC","ETH","ZEC") and not reconcile_only:
                from futures_config_worker_gate import require_entry_permission
                if config_revision is None:
                    raise ValueError("Altcoin configuration revision required")
                from smc_monitor import FRAMES
                require_entry_permission(cur,asset,config_revision,next_closed+FRAMES[timeframe])
            cur.execute("""UPDATE public.paper_scan_checkpoint_futures_v3
                SET last_closed_epoch=%s,revision=revision+1,updated_at=now()
                WHERE asset=%s AND timeframe=%s AND revision=%s
                AND ((%s AND last_closed_epoch = %s) OR (NOT %s AND last_closed_epoch < %s))
                RETURNING activation_epoch""",
                (next_closed,asset,timeframe,expected_revision,reconcile_only,next_closed,reconcile_only,next_closed))
            checkpoint=cur.fetchone()
            if checkpoint is None:
                raise StaleCheckpoint("Missing, stale or non-advancing checkpoint")
            for trade in trades:
                if trade.get("market") != "BINANCE_USDT_M_PERPETUAL":
                    raise ValueError("Futures market identity required")
                if trade["asset"]!=asset or trade["timeframe"]!=timeframe:
                    raise ValueError("Trade outside checkpoint scope")
                if int(trade["signal_close"])<checkpoint[0]:
                    raise ValueError("Trade predates fresh activation")
                revision=trade.get("revision",0)
                if asset not in ("BTC","ETH","ZEC") and not reconcile_only:
                    cur.execute("SELECT filled FROM public.paper_trade_futures_v3 WHERE setup_id=%s",(trade["setup_id"],))
                    prior=cur.fetchone()
                    if prior is None or not prior[0]:
                        require_entry_permission(cur,asset,config_revision,int(trade["signal_close"]))
                if reconcile_only:
                    cur.execute("SELECT 1 FROM public.paper_trade_futures_v3 WHERE setup_id=%s AND asset=%s AND timeframe=%s AND filled AND status=\'PENDING\'",(trade["setup_id"],asset,timeframe))
                    if cur.fetchone() is None:
                        raise StaleCheckpoint("Reconciliation requires existing filled pending trade")
                cur.execute("""INSERT INTO public.paper_trade_futures_v3
                    (setup_id,asset,timeframe,strategy,side,mode,status,filled,signal_close,revision,payload)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,0,%s::jsonb)
                    ON CONFLICT (setup_id) DO UPDATE SET
                    status=EXCLUDED.status,filled=EXCLUDED.filled,payload=EXCLUDED.payload,
                    revision=paper_trade_futures_v3.revision+1,updated_at=now()
                    WHERE paper_trade_futures_v3.revision=%s
                    AND paper_trade_futures_v3.asset=EXCLUDED.asset
                    AND paper_trade_futures_v3.timeframe=EXCLUDED.timeframe
                    AND paper_trade_futures_v3.strategy=EXCLUDED.strategy
                    AND paper_trade_futures_v3.side=EXCLUDED.side
                    AND paper_trade_futures_v3.mode=EXCLUDED.mode
                    AND paper_trade_futures_v3.signal_close=EXCLUDED.signal_close
                    RETURNING setup_id""",
                    (trade["setup_id"],asset,timeframe,trade["strategy"],trade["side"],
                     trade["mode"],trade["status"],trade["filled"],trade["signal_close"],
                     json.dumps(trade,allow_nan=False),revision))
                if cur.fetchone() is None:
                    raise StaleCheckpoint("Trade revision or identity conflict")
