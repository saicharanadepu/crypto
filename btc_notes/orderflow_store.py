"""Local durable storage for completed BTC futures orderflow minutes."""
import sqlite3
from contextlib import closing

class OrderFlowStore:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path, timeout=15)) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS btc_flow_minute (
                minute INTEGER PRIMARY KEY, buy REAL NOT NULL, sell REAL NOT NULL,
                notional REAL NOT NULL, trade_count INTEGER NOT NULL)""")

    def save(self, flow):
        # Single writer: only persist finalized, complete minutes.
        rows = [(m,b.buy,b.sell,b.notional,b.count)
                for m,b in flow.buckets.items()
                if b.complete and m < flow.current]
        with closing(sqlite3.connect(self.path, timeout=15)) as db, db:
            db.executemany("INSERT OR IGNORE INTO btc_flow_minute VALUES (?,?,?,?,?)", rows)
        return len(rows)

    def read(self, start, end):
        if end <= start:
            raise ValueError("invalid minute interval")
        with closing(sqlite3.connect(self.path, timeout=15)) as db:
            rows = db.execute("""SELECT minute,buy,sell,notional,trade_count
                FROM btc_flow_minute WHERE minute>=? AND minute<? ORDER BY minute""",
                (start,end)).fetchall()
        if len(rows) != end-start:
            return None
        return rows

    def prune(self, before):
        with closing(sqlite3.connect(self.path, timeout=15)) as db, db:
            return db.execute("DELETE FROM btc_flow_minute WHERE minute<?",(before,)).rowcount
