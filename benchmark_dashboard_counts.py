"""Offline synthetic benchmark. Run each mode in a fresh process for RSS comparison."""
import argparse
import gc
import json
import statistics
import time
import tracemalloc
from dashboard_state_v2 import TradeSnapshot
from worker_performance import peak_rss_bytes, current_rss_bytes

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("baseline", "optimized"))
    parser.add_argument("--rows", type=int, default=10000)
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if args.rows < 1 or args.repeats < 1:
        parser.error("rows and repeats must be positive")
    rows = tuple({"mode": "Forward paper", "status": "TP2" if i % 3 == 0 else "PENDING",
                  "filled": True, "side": "Short" if i % 2 else "Long",
                  "exit_price": 101 if i % 3 == 0 else None,
                  "details": {"levels": list(range(30)), "tags": ["synthetic"] * 10}}
                 for i in range(args.rows))
    snapshot = TradeSnapshot(rows)
    def legacy_counts():
        return {"long": len(snapshot.active("Long")), "short": len(snapshot.active("Short")),
                "closed": len(snapshot.closed())}
    count = legacy_counts if args.mode == "baseline" else snapshot.counts
    expected = {"long": sum(i % 3 != 0 and i % 2 == 0 for i in range(args.rows)),
                "short": sum(i % 3 != 0 and i % 2 != 0 for i in range(args.rows)),
                "closed": sum(i % 3 == 0 for i in range(args.rows))}
    times, peaks = [], []
    gc.collect()
    rss_before = current_rss_bytes()
    for _ in range(args.repeats):
        gc.collect()
        tracemalloc.start()
        start = time.perf_counter()
        try:
            assert count() == expected
            times.append(time.perf_counter() - start)
            peaks.append(tracemalloc.get_traced_memory()[1])
        finally:
            tracemalloc.stop()
    print(json.dumps({"mode": args.mode, "rows": args.rows, "repeats": args.repeats,
                      "counts": expected, "median_seconds": statistics.median(times),
                      "median_python_peak_bytes": statistics.median(peaks),
                      "rss_before_bytes": rss_before, "rss_after_bytes": current_rss_bytes(),
                      "lifetime_peak_rss_bytes": peak_rss_bytes()}, sort_keys=True))

if __name__ == "__main__":
    main()
