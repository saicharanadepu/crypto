"""Explicit read source switch; no fallback after fresh activation."""
import os
import json
from pathlib import Path
from fresh_dashboard_v2 import read_fresh_rows

def read_records(asset):
    mode=os.environ.get("PAPER_LEDGER_SOURCE","legacy")
    if mode=="legacy":
        return json.loads((Path(__file__).resolve().parent/"data"/f"{asset.lower()}_setup_outcomes.json").read_text())
    if mode not in ("fresh","futures"):
        raise ValueError("Unknown ledger source")
    import psycopg
    dsn=os.environ["PAPER_LEDGER_READ_DSN"]
    with psycopg.connect(dsn,autocommit=True,connect_timeout=5) as conn:
        if mode == "fresh":
            return read_fresh_rows(conn,asset)
        with conn.cursor() as cur:
            cur.execute("""SELECT payload,setup_id,asset,timeframe,side,mode,status,filled,revision
                FROM public.paper_trade_futures_v3
                WHERE asset=%s AND market='BINANCE_USDT_M_PERPETUAL'
                ORDER BY signal_close,setup_id""",(asset,))
            return tuple(dict(p,setup_id=i,asset=a,timeframe=t,side=s,mode=m,status=z,filled=f,revision=r)
                         for p,i,a,t,s,m,z,f,r in cur.fetchall())
