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
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS evidence (
                series TEXT NOT NULL, source TEXT NOT NULL, observed INTEGER NOT NULL,
                received INTEGER NOT NULL, value TEXT NOT NULL, unit TEXT NOT NULL,
                PRIMARY KEY(series, source, observed, received, value, unit))""")
            pk = [r["name"] for r in db.execute("PRAGMA table_info(evidence)") if r["pk"]]
            if "value" not in pk:
                pk = [r["name"] for r in db.execute("PRAGMA table_info(evidence)") if r["pk"]]
                if "value" not in pk:
                    db.execute("ALTER TABLE evidence RENAME TO evidence_legacy")
                    db.execute("""CREATE TABLE evidence (series TEXT NOT NULL, source TEXT NOT NULL, observed INTEGER NOT NULL, received INTEGER NOT NULL, value TEXT NOT NULL, unit TEXT NOT NULL, PRIMARY KEY(series, source, observed, received, value, unit))""")
                    db.execute("INSERT INTO evidence SELECT * FROM evidence_legacy")
                    db.execute("DROP TABLE evidence_legacy")
            db.execute("""CREATE TABLE IF NOT EXISTS attempts (
                series TEXT NOT NULL, source TEXT NOT NULL, received INTEGER NOT NULL,
                status TEXT NOT NULL, detail TEXT NOT NULL,
                attempt_id INTEGER PRIMARY KEY AUTOINCREMENT)""")
            columns = {r["name"] for r in db.execute("PRAGMA table_info(attempts)")}
            if "attempt_id" not in columns:
                db.execute("ALTER TABLE attempts RENAME TO attempts_legacy")
                db.execute("""CREATE TABLE attempts (series TEXT NOT NULL, source TEXT NOT NULL, received INTEGER NOT NULL, status TEXT NOT NULL, detail TEXT NOT NULL, attempt_id INTEGER PRIMARY KEY AUTOINCREMENT)""")
                db.execute("INSERT INTO attempts(series,source,received,status,detail) SELECT series,source,received,status,detail FROM attempts_legacy ORDER BY received,rowid")
                db.execute("DROP TABLE attempts_legacy")
            db.execute("CREATE INDEX IF NOT EXISTS attempts_lookup ON attempts(series,source,received,attempt_id)")
            for action in ("UPDATE", "DELETE"):
                db.execute(f"CREATE TRIGGER IF NOT EXISTS attempts_no_{action.lower()} BEFORE {action} ON attempts BEGIN SELECT RAISE(ABORT, 'immutable retrieval history'); END")
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        return db
    def record(self, series, source, observed, value, unit, received=None, *, structured=False):
        received = int(time.time()) if received is None else int(received)
        observed = int(observed)
        if observed < 0 or observed > received or not all((series, source, unit)):
            raise ValueError("Invalid provenance or timestamp")
        if structured:
            from v7_structured import encode
            payload = encode(value)
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError("Expected finite numeric observation")
            payload = json.dumps(value)
        with closing(self.connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO evidence VALUES (?,?,?,?,?,?)",
                       (series, source, observed, received, payload, unit))
            db.execute("INSERT INTO attempts(series,source,received,status,detail) VALUES (?,?,?,?,?)",
                       (series, source, received, "ok", ""))
    def failure(self, series, source, detail, received=None):
        received = int(time.time()) if received is None else int(received)
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO attempts(series,source,received,status,detail) VALUES (?,?,?,?,?)",
                       (series, source, received, "unavailable", str(detail)[:200]))
    def history(self, series, source, as_of=None):
        as_of = int(time.time()) if as_of is None else int(as_of)
        with closing(self.connect()) as db:
            return [dict(row) for row in db.execute("SELECT * FROM attempts WHERE series=? AND source=? AND received<=? ORDER BY received,attempt_id", (series,source,as_of))]
    def assessed_latest(self, series, source, max_age, as_of=None, *, source_policy=None, observation_confidence=None):
        from v7_quality import assess
        as_of = int(time.time()) if as_of is None else int(as_of)
        result = self.latest(series, source, max_age, as_of)
        result['quality'] = assess(result, as_of=as_of, max_age=max_age, source_policy=source_policy, observation_confidence=observation_confidence)
        return result
    def latest(self, series, source, max_age, as_of=None):
        as_of = int(time.time()) if as_of is None else int(as_of)
        if max_age < 0:
            raise ValueError("Negative freshness window")
        with closing(self.connect()) as db:
            row = db.execute("""SELECT * FROM evidence WHERE series=? AND source=?
                AND received<=? AND observed<=? ORDER BY observed DESC, received DESC LIMIT 1""",
                (series, source, as_of, as_of)).fetchone()
            conflicts = [] if row is None else db.execute("""SELECT DISTINCT value, unit FROM evidence WHERE series=? AND source=? AND observed=? AND received=?""", (series, source, row["observed"], row["received"])).fetchall()
            attempt = db.execute("""SELECT * FROM attempts WHERE series=? AND source=?
                AND received<=? ORDER BY received DESC, attempt_id DESC LIMIT 1""",
                (series, source, as_of)).fetchone()
        if row is None:
            return {"status":"unavailable", "value":None, "source":source}
        result = dict(row)
        result["value"] = json.loads(result["value"])
        result["status"] = "stale" if as_of-row["observed"] > max_age else "ok"
        if attempt and attempt["status"] != "ok":
            result["status"] = "unavailable"
            result["last_error"] = attempt["detail"]
        if len(conflicts) > 1:
            result["conflicts"] = [dict(value=json.loads(c["value"]), unit=c["unit"]) for c in conflicts]
            result["value"] = None
            if result["status"] == "ok":
                result["status"] = "conflicting"
        return result
