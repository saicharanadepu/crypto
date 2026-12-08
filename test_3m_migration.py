import unittest
import pandas as pd
from btc_reversal import aggregate_closed
from fresh_worker_adapter_v2 import ACTIVE_SCOPES, ENTRY_SCOPES, ASSETS

class ThreeMinuteTests(unittest.TestCase):
    def test_entry_and_exit_scopes(self):
        for asset in ASSETS:
            self.assertIn((asset,"1M"), ACTIVE_SCOPES)
            self.assertNotIn((asset,"1M"), ENTRY_SCOPES)
            self.assertIn((asset,"3M"), ENTRY_SCOPES)

    def test_closed_aggregation(self):
        start=1800000000
        data=pd.DataFrame([dict(timestamp=start+i*60,open=i+1,high=i+3,low=i,close=i+2,volume=2) for i in range(302)])
        out=aggregate_closed(data,60,180,start+302*60)
        self.assertEqual(len(out),100)
        self.assertEqual(tuple(out.iloc[0][["open","high","low","close","volume"]]),(1,5,0,4,6))
        self.assertTrue(out.timestamp.diff().dropna().eq(180).all())
        self.assertTrue((out.timestamp+180<=start+302*60).all())

if __name__=="__main__":
    unittest.main()
