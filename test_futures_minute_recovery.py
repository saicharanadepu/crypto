import pandas as pd
import pytest
import smc_monitor as m

@pytest.mark.parametrize("tf",list(m.FRAMES))
@pytest.mark.parametrize("side,stop,target,low,high,expected",[
    ("Long",95,110,94,101,"SL"),
    ("Long",95,110,99,111,"TP2"),
    ("Short",105,90,99,106,"SL"),
    ("Short",105,90,89,101,"TP2"),
    ("Long",95,110,94,111,"SL"),
    ("Short",105,90,89,106,"SL"),
])
def test_futures_exit(monkeypatch,tf,side,stop,target,low,high,expected):
    frame=pd.DataFrame([dict(timestamp=600,open=100,high=high,low=low,close=100)])
    calls=[]
    def recover(asset,start,data):
        calls.append((asset,start))
        return frame
    def forbidden(*args):
        pytest.fail("Spot recovery called")
    monkeypatch.setattr(m,"recover_futures_minutes",recover)
    monkeypatch.setattr(m,"recover_minutes",forbidden)
    row=dict(mode="Forward paper",status="PENDING",filled=True,market="BINANCE_USDT_M_PERPETUAL",timeframe=tf,side=side,entry=100,stop=stop,risk=5,tp2_price=target,filled_at=600,signal_close=600)
    m.reconcile_filled([row],"BTC",frame.iloc[:0],closed_before=660)
    assert calls==[("BTC",600)]
    assert row["status"]==expected
    assert row["execution_source"]=="Binance Futures closed 1m reconciliation"

def test_recovery_failure_no_spot_fallback(monkeypatch):
    def failed(*args):
        raise RuntimeError("Unavailable")
    def forbidden(*args):
        pytest.fail("Spot fallback called")
    monkeypatch.setattr(m,"recover_futures_minutes",failed)
    monkeypatch.setattr(m,"recover_minutes",forbidden)
    frame=pd.DataFrame(columns=["timestamp","open","high","low","close"])
    row=dict(mode="Forward paper",status="PENDING",filled=True,market="BINANCE_USDT_M_PERPETUAL",timeframe="15M",side="Long",entry=100,stop=95,risk=5,tp2_price=110,filled_at=600,signal_close=600)
    m.reconcile_filled([row],"BTC",frame,closed_before=660)
    assert row["status"]=="PENDING"
    assert row["coverage_gap"] is True
