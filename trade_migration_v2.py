"""Read-only preflight for migrating existing paper ledgers."""
import json
from pathlib import Path
from trade_lifecycle_v2 import audit_trades

def preflight(root=Path("data")):
    reports = {}
    seen = set()
    cross_asset_duplicates = []
    for path in sorted(root.glob("*_setup_outcomes.json")):
        asset = path.name.removesuffix("_setup_outcomes.json").upper()
        rows = json.loads(path.read_text())
        if not isinstance(rows, list):
            raise ValueError(f"Invalid ledger: {path}")
        reports[asset] = audit_trades(asset, rows)
        for row in rows:
            key = row["setup_id"]
            if key in seen:
                cross_asset_duplicates.append(key)
            seen.add(key)
    return {"assets": reports, "unique_ids": len(seen),
            "duplicate_ids": cross_asset_duplicates,
            "ready": bool(reports) and not cross_asset_duplicates and all(
                not r["duplicate_ids"] and not r["active_conflicts"]
                for r in reports.values())}

if __name__ == "__main__":
    report = preflight()
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["ready"] else 1)
