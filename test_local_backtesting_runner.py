import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from backtesting_lab.context import build_context, closed_context
from backtesting_lab.runner import run_batch
from smc_strategy_registry import configuration_ids

def history():
    return pd.DataFrame(dict(timestamp=list(range(0,72000,60)),open=100.,high=110.,low=90.,close=100.,volume=10.))

class LocalRegression(unittest.TestCase):
    def test_registry(self):
        ids=configuration_ids()
        self.assertEqual(len(ids),308)
        self.assertEqual(sum(x.endswith(":LIQ") for x in ids),140)
    def test_closed_context(self):
        ctx=build_context(history())
        self.assertTrue(closed_context(ctx,299)["5M"].empty)
        self.assertEqual(len(closed_context(ctx,300)["5M"]),1)
        self.assertEqual(len(closed_context(ctx,599)["5M"]),1)
    def test_checkpoint(self):
        def signal(window,side,model,htf,peer):
            if side==-1:return {}
            return {"Reference entry":100.,"Direction":"Long","Stop":95.,"TP2":110.,"Signal UTC":pd.Timestamp(int(window.timestamp.iloc[-1]),unit="s",tz="UTC")}
        with tempfile.TemporaryDirectory() as tmp, patch("backtesting_lab.runner.detect",side_effect=signal):
            db=Path(tmp)/"test.sqlite"
            a=run_batch(history(),"Strict",start=30000,end=72000,limit=2,db=db)
            b=run_batch(history(),"Strict",start=30000,end=72000,limit=2,db=db)
            self.assertEqual(a["resolved"],2)
            self.assertEqual(b["resolved"],2)
            self.assertEqual(len(b["cumulative"]),4)
            self.assertGreater(b["batch"][0]["signal_close"],a["batch"][-1]["signal_close"])
            self.assertTrue(all(x["status"]=="SL" for x in b["cumulative"]))
    def test_screening_target_does_not_stop_execution(self):
        def signal(window,side,model,htf,peer):
            if side==-1:return {}
            return {"Reference entry":100.,"Direction":"Long","Stop":95.,"TP2":110.,"Signal UTC":pd.Timestamp(int(window.timestamp.iloc[-1]),unit="s",tz="UTC")}
        with tempfile.TemporaryDirectory() as tmp, patch("backtesting_lab.runner.detect",side_effect=signal):
            args=dict(start=30000,end=72000,limit=2,db=Path(tmp)/"test.sqlite",direction=1,minimum_completed=2)
            first=run_batch(history(),"Strict",**args)
            self.assertTrue(first["target_reached"])
            self.assertFalse(first["exhausted"])
            second=run_batch(history(),"Strict",**args)
            self.assertEqual(second["resolved"],2)
            self.assertEqual(len(second["cumulative"]),4)
            self.assertGreater(second["batch"][0]["signal_close"],first["batch"][-1]["signal_close"])
    def test_interrupted_batch_resume(self):
        import sqlite3,json
        def signal(window,side,model,htf,peer):
            if side==-1 or int(window.timestamp.iloc[-1])%600: return {}
            return {"Reference entry":100.,"Direction":"Long","Stop":95.,"TP2":110.,"Signal UTC":pd.Timestamp(int(window.timestamp.iloc[-1]),unit="s",tz="UTC")}
        def interrupt(*args):
            raise RuntimeError("Simulated interruption")
        with tempfile.TemporaryDirectory() as tmp, patch("backtesting_lab.runner.detect",side_effect=signal):
            a=Path(tmp)/"interrupted.sqlite"
            b=Path(tmp)/"baseline.sqlite"
            args=dict(start=30000,end=72000,limit=50)
            with self.assertRaisesRegex(RuntimeError,"Simulated interruption"):
                run_batch(history(),"Strict",db=a,progress=interrupt,**args)
            with sqlite3.connect(a) as conn:
                saved=json.loads(conn.execute("SELECT payload FROM state").fetchone()[0])
            self.assertIn("pending_batch",saved)
            self.assertGreater(saved["cursor"],args["start"])
            resumed=run_batch(history(),"Strict",db=a,**args)
            baseline=run_batch(history(),"Strict",db=b,**args)
            self.assertEqual(resumed,baseline)
            with sqlite3.connect(a) as conn:
                final=json.loads(conn.execute("SELECT payload FROM state").fetchone()[0])
            self.assertNotIn("pending_batch",final)
            self.assertEqual(len(final["batches"]),1)
    def test_shared_signal_cache_equivalence(self):
        def signal(window,side,model,htf,peer):
            if side==-1 or int(window.timestamp.iloc[-1])%600: return {}
            return {"Reference entry":100.,"Direction":"Long","Stop":95.,"TP2":110.,"Signal UTC":pd.Timestamp(int(window.timestamp.iloc[-1]),unit="s",tz="UTC")}
        with tempfile.TemporaryDirectory() as tmp, patch("backtesting_lab.runner.detect",side_effect=signal) as detector:
            args=dict(start=30000,end=72000,limit=50)
            cache={}
            baseline=run_batch(history(),"Strict",db=Path(tmp)/"baseline.sqlite",**args)
            seeded=run_batch(history(),"Strict",db=Path(tmp)/"seed.sqlite",signal_cache=cache,**args)
            self.assertEqual(baseline,seeded)
            self.assertTrue(cache)
            detector.reset_mock()
            cached=run_batch(history(),"Strict",db=Path(tmp)/"cached.sqlite",signal_cache=cache,**args)
            self.assertEqual(baseline,cached)
            detector.assert_not_called()
    def test_five_minute_execution_scope(self):
        import sqlite3
        def signal(window,side,model,htf,peer):
            if side==-1:return {}
            return {"Reference entry":100.,"Direction":"Long","Stop":95.,"TP2":110.,"Signal UTC":pd.Timestamp(int(window.timestamp.iloc[-1]),unit="s",tz="UTC")}
        with tempfile.TemporaryDirectory() as tmp, patch("backtesting_lab.runner.detect",side_effect=signal):
            db=Path(tmp)/"test.sqlite"
            args=dict(start=30000,end=72000,limit=2,db=db)
            minute=run_batch(history(),"Strict",**args)
            five=run_batch(history(),"Strict",timeframe="5M",**args)
            self.assertEqual(five["resolved"],2)
            self.assertEqual(minute["resolved"],2)
            self.assertTrue(all(x["timeframe"]=="5M" and x["signal_close"]%300==0 for x in five["batch"]))
            with sqlite3.connect(db) as conn:
                scopes=[x[0] for x in conn.execute("SELECT scope FROM state")]
            self.assertEqual(len(scopes),2)
            self.assertTrue(any(x.startswith("BTC:5M:") for x in scopes))
    def test_missing_peer(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError,"ETH"):
                run_batch(history(),"Dow intermarket confirmation",start=30000,end=72000,db=Path(tmp)/"test.sqlite")

if __name__=="__main__":
    unittest.main()
