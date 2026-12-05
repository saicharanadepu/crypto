import unittest
from btc_live_worker import scenario, structure
class ScenarioTests(unittest.TestCase):
    def test_missing(self): self.assertEqual(scenario({}),"Unavailable")
    def test_alignment(self):
        for trend,expected in [("bullish","Bullish swing watch"),("bearish","Bearish swing risk"),("mixed","Mixed / wait for alignment")]:
            self.assertEqual(scenario({"technical":{"status":"ok","data":{"frames":{k:{"trend":trend} for k in ("Daily","4H","1H")}}}}),expected)
    def test_unclosed(self):
        rows=[dict(timestamp=i*3600,open=100+i,high=102+i,low=99+i,close=101+i) for i in range(61)]
        self.assertEqual(structure(rows,3600,60*3600)["close"],160)
    def test_gap(self):
        rows=[dict(timestamp=i*3600,open=100,high=102,low=99,close=101) for i in range(60) if i!=20]
        with self.assertRaises(ValueError): structure(rows,3600,60*3600)
if __name__=="__main__": unittest.main()
