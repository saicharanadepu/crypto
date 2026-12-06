import unittest
import pandas as pd
from btc_closure import closed_periods
class ClosureTests(unittest.TestCase):
    def test_calendar_and_rolling(self):
        dates=pd.date_range("2023-01-01","2024-12-31",tz="UTC")
        d=pd.DataFrame(dict(timestamp=dates.astype("int64")//10**9,open=1.,high=2.,low=.5,close=1.5,volume=1.))
        now=int(pd.Timestamp("2025-01-01",tz="UTC").timestamp())
        for tf,n in (("1D",731),("1M",24),("3M",8),("6M",4),("1Y",2),("12M",13)):
            self.assertEqual(len(closed_periods(d,tf,now)),n)
        self.assertEqual(closed_periods(d,"1Y",now).volume.iloc[-1],366)
        self.assertEqual(len(closed_periods(d.iloc[1:],"1Y",now)),1)
        self.assertTrue((closed_periods(d,"1W",now).start.dt.weekday==0).all())
        self.assertEqual(len(closed_periods(d,"1Y",now-1)),1)
