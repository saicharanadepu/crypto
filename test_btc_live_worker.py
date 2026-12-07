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
from unittest.mock import patch
from btc_live_worker import dominance

class DominanceTests(unittest.TestCase):
    def setUp(self):
        self.clock=patch("btc_live_worker.time.time",return_value=100000)
        self.clock.start()
        self.addCleanup(self.clock.stop)
        self.primary={"data":{"market_cap_percentage":{"btc":55,"usdt":4},"total_market_cap":{"usd":1000000},"updated_at":99900}}
        self.backup={"bitcoin_dominance_percentage":54,"market_cap_usd":1000000,"last_updated":99900}
    @patch("btc_live_worker.get")
    def test_primary(self,get):
        self.primary["data"]["market_cap_change_percentage_24h_usd"]=2
        coin={"price_change_percentage_24h":4,"market_cap_change_percentage_24h":4,"last_updated":"1970-01-02T03:45:00Z"}
        get.side_effect=[self.primary,[coin]]
        result=dominance()
        self.assertEqual(result["provider"],"CoinGecko")
        self.assertEqual(result["price_change_24h"],4)
        self.assertAlmostEqual(result["dominance_change_24h_pp"],55-55*1.02/1.04)
        self.assertEqual(get.call_count,2)
        self.assertEqual(get.call_args_list[0].args[0],"https://api.coingecko.com/api/v3/global")
        self.assertEqual(get.call_args_list[1].args[0],"https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&ids=bitcoin")
    @patch("btc_live_worker.get")
    def test_optional_enrichment_failure(self,get):
        get.side_effect=[self.primary,OSError("rate limit")]
        result=dominance()
        self.assertEqual(result["provider"],"CoinGecko")
        self.assertEqual(result["btc_d"],55)
        self.assertNotIn("dominance_change_24h_pp",result)
        self.assertEqual(get.call_count,2)
    @patch("btc_live_worker.get")
    def test_fallback(self,get):
        get.side_effect=[OSError("rate limit"),self.backup]
        result=dominance()
        self.assertEqual(result["provider"],"CoinPaprika")
        self.assertIsNone(result["usdt_d"])
    @patch("btc_live_worker.get")
    def test_stale_primary(self,get):
        self.primary["data"]["updated_at"]=90000
        get.side_effect=[self.primary,self.backup]
        self.assertEqual(dominance()["provider"],"CoinPaprika")
    @patch("btc_live_worker.get")
    def test_both_stale(self,get):
        self.primary["data"]["updated_at"]=90000
        self.backup["last_updated"]=90000
        get.side_effect=[self.primary,self.backup]
        with self.assertRaises(ValueError): dominance()
    @patch("btc_live_worker.get")
    def test_invalid_values(self,get):
        self.primary["data"]["market_cap_percentage"]["btc"]=float("nan")
        self.backup["bitcoin_dominance_percentage"]=101
        get.side_effect=[self.primary,self.backup]
        with self.assertRaises(ValueError): dominance()

if __name__=="__main__": unittest.main()
