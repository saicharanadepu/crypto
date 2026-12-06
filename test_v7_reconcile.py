import unittest
import tempfile
from pathlib import Path
from v7_store import EvidenceStore
from v7_decision_gate import decision
from v7_reconcile import reconcile

class ReconcileTests(unittest.TestCase):
    def test_comparable(self):
        a=dict(series="flow",source="A",observed=100,value=10,unit="USD")
        b=dict(a,source="B",value=12)
        self.assertEqual(len(reconcile([a,b])[0]),1)
        self.assertEqual(reconcile([a,b],{"flow":2})[0],[])
        self.assertEqual(reconcile([a,dict(b,observed=101)])[0],[])
        self.assertEqual(reconcile([a,dict(b,unit="BTC")])[0][0]["reason"],"unit_mismatch")
        self.assertEqual(reconcile([a,dict(b,series="other")])[0],[])
    def test_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=EvidenceStore(Path(tmp)/"e.db")
            policy={}
            specs=[]
            for source,value in (("A",10),("B",12)):
                store.record("flow",source,100,value,"USD",110)
                policy[source]=dict(source=source,basis="test",known_at=90,reliability=.8)
                specs.append(dict(series="flow",source=source,max_age=30,confidence=.8,transform=lambda v:1))
            result=decision(store,specs,as_of=120,source_policy=policy)
            self.assertIsNone(result["score"])
            self.assertEqual(len(result["conflicts"]),1)
            self.assertEqual(len(result["excluded"]),2)
            result=decision(store,specs,as_of=120,source_policy=policy,tolerances={"flow":2})
            self.assertEqual(result["status"],"BULLISH")

if __name__ == "__main__":
    unittest.main()
