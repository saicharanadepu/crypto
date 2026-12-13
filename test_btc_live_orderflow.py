import unittest
from btc_notes.live_orderflow import OrderFlow

def event(i, minute, qty=1, maker=False, price=100):
    return dict(e="aggTrade",s="BTCUSDT",a=i,T=minute*60000+1,p=str(price),q=str(qty),m=maker)

class TestOrderFlow(unittest.TestCase):
    def test_closed_features_and_cvd(self):
        f=OrderFlow()
        f.ingest(event(1,10))
        f.ingest(event(2,11,3))
        f.ingest(event(3,11,1,True,200))
        self.assertFalse(f.ingest(event(3,11,1,True,200)))
        self.assertIsNone(f.closed_features(11,1))
        f.ingest(event(4,12))
        x=f.closed_features(11,1)
        self.assertEqual(x["delta"],2)
        self.assertEqual(x["vwap"],125)
        self.assertEqual(x["imbalance"],.5)
        self.assertEqual(f.cumulative_delta(11,12),2)
        self.assertIsNone(f.cumulative_delta(10,12))

    def test_gap_and_disconnect(self):
        f=OrderFlow()
        f.ingest(event(1,10))
        f.ingest(event(2,11))
        f.ingest(event(4,11))
        f.ingest(event(5,12))
        self.assertIsNone(f.closed_features(11,1))
        f.invalidate()
        f.ingest(event(6,13))
        f.ingest(event(7,14))
        self.assertIsNone(f.closed_features(12,1))
        self.assertIsNotNone(f.closed_features(13,1))

if __name__ == "__main__":
    unittest.main()
