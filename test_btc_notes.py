import unittest
import numpy as np
import pandas as pd
from btc_notes.btc_price_action import CONFIGS, signals
from btc_notes.btc_technical_research import CONFIGS as TECH, signals as tech
from btc_notes.btc_price_action_backtest import ALL_CONFIGS, backtest
from btc_notes.paper_adapter import append_confirmed
from unittest.mock import patch

class NotesTests(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(42)
        c=100+np.cumsum(rng.normal(0,.3,180))
        o=np.r_[c[0],c[:-1]]
        self.d=pd.DataFrame(dict(timestamp=np.arange(len(c))*60,open=o,close=c,high=np.maximum(o,c)+.2,low=np.minimum(o,c)-.2,volume=100.))
    def test_registry(self):
        self.assertEqual(len(set(ALL_CONFIGS)),47)
    def test_causality(self):
        for configs,fn in ((CONFIGS,signals),(TECH,tech)):
            for key in configs:
                full=fn(self.d,key)
                partial=fn(self.d.iloc[:120],key)
                pd.testing.assert_frame_equal(full[full["index"]<120].reset_index(drop=True),partial.reset_index(drop=True),check_dtype=False)
    def test_next_open(self):
        s=pd.DataFrame([dict(index=100,side="BUY",reference=100,stop=95,target=110,configuration="PA01:early")])
        out=backtest(self.d,"PA01:early",candidates=s,max_stop_pct=20)
        self.assertEqual(len(out),1)
        self.assertEqual(out.iloc[0].entry_index,101)
    def test_duplicate(self):
        rows=[]; active=[]; seen=set(); existing=set()
        s=pd.DataFrame([dict(index=179,side="BUY",reference=100,stop=99,target=102)])
        with patch("btc_notes.paper_adapter.collect_signals",return_value=s):
            for _ in range(2):
                append_confirmed(self.d,"BTC","1M","Forward paper",60,rows,active,seen,existing,enabled=["PA01:early"])
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["side"],"Long")
        self.assertFalse(rows[0]["filled"])
    def test_directional_filter_same_candle(self):
        from btc_notes.btc_confirmation_filters import filter_signals
        d=self.d.copy()
        d["close"]=np.arange(len(d),dtype=float)+100
        s=pd.DataFrame([dict(index=100,side="BUY"),dict(index=100,side="SELL")])
        out=filter_signals(d,s,rsi=True)
        self.assertEqual(out.side.tolist(),["BUY"])
    def test_sweep_anchor_and_retest_sequence(self):
        d=pd.DataFrame(dict(timestamp=np.arange(30)*60,open=100.,high=101.,low=99.,close=100.,volume=100.))
        d.loc[21,["open","high","low","close"]]=[99.,101.,98.5,100.5]
        d.loc[22,["open","high","low","close"]]=[100.5,102.,100.5,101.5]
        d.loc[23,["open","high","low","close"]]=[101.5,102.,101.,101.8]
        early=signals(d,"PA01:early",max_stop_pct=10)
        self.assertEqual(early.iloc[0]["index"],21)
        self.assertAlmostEqual(early.iloc[0].stop,98.5-.25*(13*2+2.5)/14)
        breakout=signals(d,"PA01:breakout",max_stop_pct=10)
        retest=signals(d,"PA01:retest",max_stop_pct=10)
        self.assertEqual(breakout.iloc[0]["index"],22)
        self.assertEqual(retest.iloc[0]["index"],23)
        self.assertTrue(signals(d.iloc[:23],"PA01:retest",max_stop_pct=10).empty)
if __name__=="__main__": unittest.main()
