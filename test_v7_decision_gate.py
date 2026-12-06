import tempfile
import unittest
from pathlib import Path
from v7_store import EvidenceStore
from v7_decision_gate import decision

class GateTests(unittest.TestCase):
    def test_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = EvidenceStore(Path(tmp)/"evidence.db")
            store.record("rate","FRED",100,4,"percent",110)
            policy = {"FRED":dict(source="FRED",basis="test policy",known_at=90,reliability=.8)}
            calls = []
            def transform(value):
                calls.append(value)
                return 1
            spec = dict(series="rate",source="FRED",max_age=30,confidence=.8,transform=transform)
            def run(t, specs=None):
                return decision(store,[spec] if specs is None else specs,as_of=t,source_policy=policy)
            self.assertEqual(run(105)["status"],"INSUFFICIENT_DATA")
            self.assertEqual(run(131)["status"],"INSUFFICIENT_DATA")
            self.assertEqual(calls,[])
            self.assertEqual(run(120)["status"],"BULLISH")
            store.failure("rate","FRED","offline",121)
            self.assertIsNone(run(122)["score"])
            self.assertEqual(calls,[4])
            store.record("rate","FRED",122,4,"percent",123)
            store.record("rate","FRED",122,5,"percent",123)
            self.assertIsNone(run(123)["score"])
            self.assertEqual(calls,[4])
            self.assertIsNone(run(123,[])["score"])
            with self.assertRaises(ValueError):
                run(123,[spec,spec])

if __name__ == "__main__":
    unittest.main()
