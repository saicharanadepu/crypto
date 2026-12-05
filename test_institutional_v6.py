import unittest
from institutional_v6 import assess,position_limit,backtest
class Tests(unittest.TestCase):
    def test_missing(self): self.assertEqual(assess({})["state"],"UNAVAILABLE")
    def test_risk(self): self.assertAlmostEqual(position_limit(10000,.01,100,90,.2),1000)
    def test_invalid(self):
        with self.assertRaises(ValueError): position_limit(10000,.01,100,110,.2)
    def test_flat(self):
        rows=[dict(timestamp=i*86400,open=100,close=100) for i in range(60)]
        self.assertEqual(backtest(rows)["net_return"],0)
    def test_gap(self):
        rows=[dict(timestamp=i*86400,open=100,close=100) for i in range(60) if i!=20]
        with self.assertRaises(ValueError): backtest(rows)
if __name__=="__main__": unittest.main()
