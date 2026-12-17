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
        assert any(x.label=="Run full historical period" for x in app.button)
        from backtesting_lab.runner import FRAMES
        assert set(next(x for x in app.selectbox if x.label=="Timeframe").options)==set(FRAMES)
        assert next(x for x in app.selectbox if x.label=="Coin").options==["BTC","ETH","SOL","ZEC"]
        app.selectbox(key="asset_workspace_selection").set_value("ETH").run(timeout=60)
        assert not app.exception
        assert any("BTC/USD only" in x.value for x in app.info)
