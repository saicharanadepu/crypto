import tempfile
import unittest
from pathlib import Path
from v7_store import EvidenceStore

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/"evidence.db"
        self.store = EvidenceStore(self.path)

    def test_persistence_and_as_of(self):
        self.store.record("rate","FRED",100,4.5,"percent",110)
        self.store.record("rate","FRED",100,4.7,"percent",120)
        reopened = EvidenceStore(self.path)
        self.assertEqual(reopened.latest("rate","FRED",100,115)["value"],4.5)
        self.assertEqual(reopened.latest("rate","FRED",100,125)["value"],4.7)
        self.assertEqual(reopened.latest("rate","FRED",100,105)["status"],"unavailable")

    def test_stale_failure_recovery(self):
        self.store.record("rate","FRED",100,4.5,"percent",110)
        self.assertEqual(self.store.latest("rate","FRED",10,111)["status"],"stale")
        self.store.failure("rate","FRED","offline",112)
        self.assertEqual(self.store.latest("rate","FRED",100,113)["status"],"unavailable")
        self.store.record("rate","FRED",100,4.5,"percent",114)
        self.assertEqual(self.store.latest("rate","FRED",100,115)["status"],"ok")

    def test_conflict_and_duplicate(self):
        for value in (4, 5, 4):
            self.store.record("rate","FRED",100,value,"percent",110)
        result = self.store.latest("rate","FRED",100,110)
        self.assertEqual(result["status"],"conflicting")
        self.assertIsNone(result["value"])
        self.assertEqual(len(result["conflicts"]),2)

    def test_legacy_migration(self):
        import sqlite3
        path = Path(self.tmp.name)/"legacy.db"
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE evidence (series TEXT NOT NULL, source TEXT NOT NULL, observed INTEGER NOT NULL, received INTEGER NOT NULL, value TEXT NOT NULL, unit TEXT NOT NULL, PRIMARY KEY(series,source,observed,received))")
            db.execute("INSERT INTO evidence VALUES (?,?,?,?,?,?)",("rate","FRED",100,110,"4","percent"))
        store = EvidenceStore(path)
        self.assertEqual(store.latest("rate","FRED",100,110)["value"],4)
        store.record("rate","FRED",100,5,"percent",110)
        self.assertEqual(store.latest("rate","FRED",100,110)["status"],"conflicting")

    def test_invalid(self):
        for value in (float("nan"),float("inf"),True,"4"):
            with self.assertRaises(ValueError):
                self.store.record("rate","FRED",100,value,"percent",110)
        with self.assertRaises(ValueError):
            self.store.record("rate","FRED",120,4,"percent",110)

if __name__ == "__main__":
    unittest.main()
