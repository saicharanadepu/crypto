"""Regression for invalid exit-pass candles leaking into entry scans."""
import unittest
from unittest.mock import patch
import pandas as pd
import fresh_market_worker_v2 as worker


class InvalidCandleCacheTest(unittest.TestCase):
    def test_invalid_minute_cache_is_not_used_as_peer_context(self):
        now = 12000
        scopes = [("BTC", "1M"), ("ETH", "1M")]
        def fetch(step, asset):
            count = 99 if asset == "BTC" else 100
            return pd.DataFrame({"timestamp": list(range(now-count*step, now, step))})
        with patch.multiple(worker, ACTIVE_SCOPES=scopes,
                            FRAMES={"1M": 60}), \
             patch.object(worker, "load_scope", return_value=((None, None, None), [])), \
             patch.object(worker, "reconcile_filled"), \
             patch.object(worker, "run_scope") as scan:
            results, failures = worker.run_cycle(None, fetch=fetch, clock=lambda: now)
        self.assertEqual(results, {})
        self.assertEqual(failures[("BTC", "1M")], "ValueError")
        self.assertEqual(failures[("ETH", "1M")], "Missing strategy context")
        scan.assert_not_called()


if __name__ == "__main__":
    unittest.main()
