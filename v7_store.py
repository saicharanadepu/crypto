"""V7 append-only evidence store. Separate from portfolio and scanner state."""
import sqlite3
import json
import math
import time
from contextlib import closing

class EvidenceStore:
    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS evidence (
                series TEXT NOT NULL, source TEXT NOT NULL, observed INTEGER NOT NULL,
                received INTEGER NOT NULL, value TEXT NOT NULL, unit TEXT NOT NULL,
                PRIMARY KEY(series, source, observed, received))""")
            db.execute("""CREATE TABLE IF NOT EXISTS attempts (
                series TEXT NOT NULL, source TEXT NOT NULL, received INTEGER NOT NULL,
                status TEXT NOT NULL, detail TEXT NOT NULL,
                PRIMARY KEY(series, source, received))""")
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        return db
    def record(self, series, source, observed, value, unit, received=None):
        received = int(time.time()) if received is None else int(received)
        observed = int(observed)
        if observed < 0 or observed > received or not all((series, source, unit)):
            raise ValueError("Invalid provenance or timestamp")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("Expected finite numeric observation")
        with closing(self.connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO evidence VALUES (?,?,?,?,?,?)",
                       (series, source, observed, received, json.dumps(value), unit))
            db.execute("INSERT OR REPLACE INTO attempts VALUES (?,?,?,?,?)",
                       (series, source, received, "ok", ""))
    def failure(self, series, source, detail, received=None):
        received = int(time.time()) if received is None else int(received)
        with closing(self.connect()) as db, db:
            db.execute("INSERT OR REPLACE INTO attempts VALUES (?,?,?,?,?)",
                       (series, source, received, "unavailable", str(detail)[:200]))
    def latest(self, series, source, max_age, as_of=None):
        as_of = int(time.time()) if as_of is None else int(as_of)
        if max_age < 0:
            raise ValueError("Negative freshness window")
        with closing(self.connect()) as db:
            row = db.execute("""SELECT * FROM evidence WHERE series=? AND source=?
                AND received<=? AND observed<=? ORDER BY observed DESC, received DESC LIMIT 1""",
                (series, source, as_of, as_of)).fetchone()
            attempt = db.execute("""SELECT * FROM attempts WHERE series=? AND source=?
                AND received<=? ORDER BY received DESC LIMIT 1""",
                (series, source, as_of)).fetchone()
        if row is None:
            return {"status":"unavailable", "value":None, "source":source}
        result = dict(row)
        result["value"] = json.loads(result["value"])
        result["status"] = "stale" if as_of-row["observed"] > max_age else "ok"
        if attempt and attempt["status"] != "ok":
            result["status"] = "unavailable"
            result["last_error"] = attempt["detail"]
        return result
