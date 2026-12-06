import unittest
import tempfile
from pathlib import Path
from v7_store import EvidenceStore
from v7_treasury import ingest,SOURCE

class TreasuryTests(unittest.TestCase):
    def test_ingest_and_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=EvidenceStore(Path(tmp)/"macro.db")
            now=1767312000
            csv="Date,2 Yr,10 Yr\n01/01/2026,4.1,4.5\n01/03/2026,99,99\n"
            self.assertEqual(ingest(store,now=now,fetch=lambda u:csv)["treasury_2y"],"ok")
            self.assertEqual(store.latest("treasury_2y",SOURCE,172800,now)["value"],4.1)
            self.assertEqual(ingest(store,now=now+1,fetch=lambda u:"invalid")["treasury_2y"],"unavailable")
            self.assertEqual(store.latest("treasury_2y",SOURCE,172800,now+1)["status"],"unavailable")
