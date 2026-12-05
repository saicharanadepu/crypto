import unittest
from btc_live_worker import scenario
class ScenarioTests(unittest.TestCase):
    def test_missing(self): self.assertEqual(scenario({}),"Unavailable")
    def test_states(self):
        for state,expected in [("breakout","Bullish breakout watch"),("breakdown","Bearish breakdown watch"),("range","Range / consolidation")]:
            self.assertEqual(scenario({"technical":{"status":"ok","data":{"state":state}}}),expected)
if __name__=="__main__": unittest.main()
