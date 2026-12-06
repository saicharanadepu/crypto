import unittest
import pandas as pd
from unlock_impact import event_study, calendar_rows
class TestUnlockImpact(unittest.TestCase):
    def test_windows(self):
        t=pd.Timestamp("2025-01-08T00:00:00Z")
        dates=pd.date_range(t-pd.Timedelta(days=8),t+pd.Timedelta(days=8),freq="h")
        d=pd.DataFrame({"timestamp":dates.astype("int64")//10**9,"close":100.,"volume":1.})
        e={"Pair":"TESTUSDT","Unlock UTC":t.isoformat()}
        r=event_study(e,d,d,t+pd.Timedelta(hours=25))
        self.assertEqual(r["+24h return %"],0)
        self.assertEqual(r["+48h status"],"Pending")
        self.assertEqual(r["-168h status"],"Measured")
        self.assertEqual(event_study(e,d.iloc[:2],d,t+pd.Timedelta(hours=25))["+24h status"],"Missing candles")
        self.assertEqual(calendar_rows([e],t)[0]["Phase"],"Upcoming")
if __name__=="__main__": unittest.main()
