import unittest
import pandas as pd
from engine import analyze
class EngineTests(unittest.TestCase):
    def fixture(self):
        return pd.DataFrame({'open':[100.]*80,'high':[101.]*80,'low':[99.]*80,'close':[100.]*80,'volume':[100.]*80})
    def test_flat(self):
        d=self.fixture(); self.assertEqual(analyze(d,d)['Signal'],'WAIT')
    def test_breakdown(self):
        d=self.fixture(); h=self.fixture(); d.loc[79,['low','close']]=[89,90]
        self.assertEqual(analyze(d,h)['Signal'],'EXIT REVIEW')
    def test_sweep(self):
        d=self.fixture(); h=self.fixture(); d.loc[79,'low']=95
        self.assertEqual(analyze(d,h)['Signal'],'REVERSAL WATCH')
    def test_rally(self):
        d=self.fixture(); h=self.fixture(); d.loc[79,['high','close']]=[110,109]; h.loc[77,['high','close']]=[105,104]; h.loc[79,['high','low','close','volume']]=[105,101,104,200]
        self.assertEqual(analyze(d,h)['Signal'],'RALLY WATCH')
if __name__=='__main__': unittest.main()
