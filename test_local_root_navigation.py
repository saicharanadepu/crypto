from streamlit.testing.v1 import AppTest
from unittest.mock import patch
from pathlib import Path
import tempfile

def test_root_backtesting_navigation():
    with tempfile.TemporaryDirectory() as tmp, patch("coindcx_universe.load",return_value=([],[])), patch("coindcx_universe.universe",side_effect=lambda pairs,contracts:pairs), patch("backtesting_lab.app.DEFAULT_RESULTS",Path(tmp)/"results.sqlite"):
        app=AppTest.from_file("app.py")
        app.query_params["page"]="BTC Intelligence"
        app.session_state["asset_backtesting_workspace"]="Backtesting"
        app.run(timeout=60)
        assert not app.exception
        assert any(x.label=="Asset Intelligence" for x in app.selectbox)
        assert any(x.label=="Run next 50" or "Run next 50" in x.label for x in app.button)
        frames = next(x for x in app.selectbox if x.label=="Timeframe").options
        assert frames == ["1M", "3M", "5M", "15M", "30M", "1H", "4H", "6H", "12H", "1D", "1W"]
        eth = AppTest.from_file("app.py")
        eth.query_params["page"] = "ETH Intelligence"
        eth.session_state["asset_backtesting_workspace"] = "Backtesting"
        eth.run(timeout=60)
        assert not eth.exception
        assert any("BTC/USD only" in x.value for x in eth.info)
