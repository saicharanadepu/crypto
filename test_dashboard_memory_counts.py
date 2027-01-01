"""Regression coverage for copy-free dashboard counts."""
import unittest
from unittest.mock import patch
from dashboard_state_v2 import TradeSnapshot

def row(status="PENDING", side="Long", filled=True, mode="Forward paper", exit_price=None):
    return dict(status=status, side=side, filled=filled, mode=mode,
                exit_price=exit_price, details={"levels": [1, 2, 3]})

class DashboardMemoryCountsTests(unittest.TestCase):
    def test_counts_match_materialized_views(self):
        rows = (
            row(), row(side="Short"), row(status="SL", exit_price=99),
            row(status="TP2", exit_price=101), row(status="EXPIRED", exit_price=0),
            row(status="GAP", exit_price=99), row(status="TP3", exit_price=103),
            row(status="SL"), row(filled=False), row(mode="Historical replay"),
            row(status="TP2", filled=False, exit_price=101), row(side="Other"),
            row(status="EXPIRED", mode="Historical replay", exit_price=99),
        )
        snapshot = TradeSnapshot(rows)
        expected = {"long": len(snapshot.active("Long")),
                    "short": len(snapshot.active("Short")),
                    "closed": len(snapshot.closed())}
        self.assertEqual(expected, {"long": 1, "short": 1, "closed": 3})
        with patch("dashboard_state_v2.deepcopy", side_effect=AssertionError("copy during counts")):
            self.assertEqual(snapshot.counts(), expected)

    def test_empty_snapshot(self):
        self.assertEqual(TradeSnapshot(()).counts(), {"long": 0, "short": 0, "closed": 0})

    def test_materialized_views_still_isolate_nested_payload(self):
        original = (row(), row(status="SL", exit_price=99))
        snapshot = TradeSnapshot(original)
        snapshot.active()[0]["details"]["levels"].append(4)
        snapshot.closed()[0]["details"]["levels"].append(5)
        self.assertEqual(original[0]["details"]["levels"], [1, 2, 3])
        self.assertEqual(original[1]["details"]["levels"], [1, 2, 3])

    def test_large_snapshot_parity(self):
        snapshot = TradeSnapshot(tuple(row(status="TP2", exit_price=101) if i % 3 == 0
                                       else row(side="Short" if i % 2 else "Long")
                                       for i in range(10000)))
        expected = {"long": len(snapshot.active("Long")),
                    "short": len(snapshot.active("Short")),
                    "closed": len(snapshot.closed())}
        self.assertEqual(snapshot.counts(), expected)

if __name__ == "__main__":
    unittest.main()
