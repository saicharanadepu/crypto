import tempfile
import unittest
from pathlib import Path
from v7_store import EvidenceStore
from v7_structured import encode

class StructuredTests(unittest.TestCase):
    def test_roundtrip_and_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = EvidenceStore(Path(tmp)/"evidence.db")
            row = dict(kind="news",source_url="https://example.org/report",subject="BTC",claim="reported flow")
            store.record("news","publisher",100,row,"document",110,structured=True)
            self.assertEqual(store.latest("news","publisher",30,110)["value"],row)
            store.record("news","publisher",100,dict(row,claim="different flow"),"document",110,structured=True)
            self.assertEqual(store.latest("news","publisher",30,110)["status"],"conflicting")
    def test_validation(self):
        row = dict(kind="wallet_attribution",source_url="https://example.org/report",subject="wallet",claim="possible attribution")
        for bad in (row,dict(row,attribution_status="certain"),dict(row,source_url="http://example.org",attribution_status="suspected")):
            with self.assertRaises(ValueError):
                encode(bad)
        self.assertIn("suspected",encode(dict(row,attribution_status="suspected")))
        with self.assertRaises(ValueError):
            encode(dict(row,attribution_status="unknown",amount=float("nan")))

if __name__ == "__main__":
    unittest.main()
