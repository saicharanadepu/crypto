"""Explicit read source switch; no fallback after fresh activation."""
import os
import json
from pathlib import Path
from fresh_dashboard_v2 import read_fresh_rows

def read_records(asset):
    mode=os.environ.get("PAPER_LEDGER_SOURCE","legacy")
    if mode=="legacy":
        return json.loads((Path(__file__).resolve().parent/"data"/f"{asset.lower()}_setup_outcomes.json").read_text())
    if mode!="fresh":
        raise ValueError("Unknown ledger source")
    import psycopg
    dsn=os.environ["PAPER_LEDGER_READ_DSN"]
    with psycopg.connect(dsn,autocommit=True,connect_timeout=5) as conn:
        return read_fresh_rows(conn,asset)
