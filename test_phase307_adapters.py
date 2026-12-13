import unittest
from btc_notes.phase307_adapters import ADAPTERS, resolve_adapter, dispatch
from btc_notes.phase307_timeframes import SCOPES, STRATEGIES

class AdapterTests(unittest.TestCase):
    def test_coverage(self):
        self.assertEqual(set(ADAPTERS), {f"{s}:{t}" for s in STRATEGIES for t in SCOPES})
        self.assertEqual(len(ADAPTERS), 30)
        self.assertEqual(sum(not a.experimental for a in ADAPTERS.values()), 2)
    def test_safety(self):
        for a in ADAPTERS.values():
            self.assertFalse(a.real_enabled)
            self.assertFalse(a.paper_enabled)
            self.assertEqual(a.side, STRATEGIES[a.strategy])
    def test_dispatch(self):
        for key, a in ADAPTERS.items():
            self.assertIs(dispatch(a.strategy, a.scope.setup, {key: lambda adapter: adapter}), a)
    def test_missing_engine(self):
        with self.assertRaises(KeyError):
            dispatch("bull_flag", "15m", {})
    def test_unknown_scope(self):
        with self.assertRaises(KeyError):
            resolve_adapter("bull_flag", "7m")

if __name__ == "__main__":
    unittest.main()
