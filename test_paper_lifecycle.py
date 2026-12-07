import unittest
from unittest.mock import patch
import pandas as pd
from smc_monitor import advance,reconcile_filled

def trade(side="Long"):
    return dict(mode="Forward paper",status="PENDING",filled=True,timeframe="1M",side=side,entry=100.,stop=95. if side=="Long" else 105.,risk=5.,tp2_price=110. if side=="Long" else 90.,tp1_price=105. if side=="Long" else 95.,filled_at=60,signal_close=60,last_bar=60)
def bars(*rows):
    return pd.DataFrame(rows,columns=["timestamp","open","high","low","close"])
class Lifecycle(unittest.TestCase):
    def test_gap_keeps_filled_trade(self):
        r=trade()
        advance(r,bars((180,100,102,98,100)).iloc[0],60)
        self.assertEqual(r["status"],"PENDING")
        self.assertEqual(r["last_bar"],60)
    def test_stop_and_idempotency(self):
        r=trade("Short")
        d=bars((120,100,106,99,105))
        reconcile_filled([r],"BTC",d)
        self.assertEqual(r["status"],"SL")
        self.assertLess(r["net_r"],0)
        before=r.copy()
        reconcile_filled([r],"BTC",d)
        self.assertEqual(r,before)
    def test_target(self):
        r=trade()
        reconcile_filled([r],"BTC",bars((120,100,111,99,110)))
        self.assertEqual(r["status"],"TP2")
        self.assertGreater(r["net_r"],0)
    def test_gap_recovery(self):
        r=trade()
        d=bars((180,100,102,98,100))
        with patch("smc_monitor.recover_minutes",return_value=bars((120,100,101,94,95),(180,100,102,98,100))):
            reconcile_filled([r],"BTC",d)
        self.assertEqual(r["status"],"SL")
    def test_same_bar_conservative(self):
        r=trade()
        reconcile_filled([r],"BTC",bars((120,100,111,94,100)))
        self.assertEqual(r["status"],"SL")
        self.assertTrue(r["same_bar_conflict"])
if __name__=="__main__": unittest.main()
