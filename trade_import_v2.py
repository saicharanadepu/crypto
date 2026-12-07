"""Explicit shadow import; never modifies source files."""
import json
from pathlib import Path
from trade_lifecycle_v2 import audit_trades
from trade_db_v2 import insert_trade

def import_ledgers(conn, root=Path("data")):
    snapshot={}
    ids=set()
    for path in sorted(root.glob("*_setup_outcomes.json")):
        asset=path.name.removesuffix("_setup_outcomes.json").upper()
        rows=json.loads(path.read_text())
        if not isinstance(rows,list):
            raise ValueError(f"Invalid ledger: {path}")
        audit=audit_trades(asset,rows)
        if audit["duplicate_ids"] or audit["active_conflicts"]:
            raise ValueError(f"Unresolved ledger conflicts: {asset}")
        for row in rows:
            key=row["setup_id"]
            if key in ids:
                raise ValueError("Cross-ledger duplicate")
            ids.add(key)
            snapshot[key]=(asset,row)
    if not snapshot:
        raise ValueError("No source records")
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("LOCK TABLE paper_trade_v2 IN SHARE ROW EXCLUSIVE MODE")
        for asset,row in snapshot.values():
            insert_trade(conn,asset,row)
        with conn.cursor() as cur:
            cur.execute("SELECT setup_id,asset,payload FROM paper_trade_v2")
            actual={key:(asset,row) for key,asset,row in cur.fetchall()}
        if actual!=snapshot:
            raise ValueError("Shadow database parity failed; import rolled back")
    return {"records":len(snapshot),"assets":len({a for a,_ in snapshot.values()}),"parity":True}
