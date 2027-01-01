import unittest
import tracemalloc
from worker_performance import measure_cycle, current_rss_bytes

class MemoryDiagnosticsTests(unittest.TestCase):
    def test_cycle(self):
        def cycle(conn, fetch):
            return [fetch("candles", "BTC"), fetch("candles", "BTC")]
        result, metrics = measure_cycle(None, lambda step, asset: asset, cycle=cycle)
        self.assertEqual(result, ["BTC", "BTC"])
        self.assertEqual(metrics["provider_calls"], 2)
        self.assertEqual(metrics["calls_by_scope"], {"BTC:candles": 2})
        self.assertEqual(metrics["python_peak_scope"], "cycle")
        if metrics["rss_before_bytes"] is not None and metrics["rss_after_bytes"] is not None:
            self.assertEqual(metrics["rss_delta_bytes"], metrics["rss_after_bytes"] - metrics["rss_before_bytes"])
        self.assertFalse(tracemalloc.is_tracing())

    def test_external_trace(self):
        tracemalloc.start()
        try:
            _, metrics = measure_cycle(None, None, cycle=lambda conn, fetch: None)
            self.assertTrue(tracemalloc.is_tracing())
            self.assertEqual(metrics["python_peak_scope"], "existing_trace")
        finally:
            tracemalloc.stop()

    def test_exception_cleanup(self):
        def fail(conn, fetch):
            raise RuntimeError("test")
        with self.assertRaises(RuntimeError):
            measure_cycle(None, None, cycle=fail)
        self.assertFalse(tracemalloc.is_tracing())

if __name__ == "__main__":
    unittest.main()
