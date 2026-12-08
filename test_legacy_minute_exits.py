import pandas as pd
import pytest
import smc_monitor as monitor

@pytest.mark.parametrize("asset", ["BTC","ETH","SOL","ZEC"])
@pytest.mark.parametrize("side", ["Long","Short"])
@pytest.mark.parametrize("tf", ["1M","15M","1H","4H"])
def test_minute_exit_ignores_coarse_checkpoint(asset,side,tf,monkeypatch):
    t=1700000040
    sign=1 if side=="Long" else -1
    row=dict(mode="Forward paper",status="PENDING",filled=True,
             filled_at=t,last_bar=t+3600,timeframe=tf,side=side,
             entry=100,stop=100-sign*5,risk=5,tp2_price=100+sign*10,
             signal_close=t)
    data=pd.DataFrame([dict(timestamp=t,open=100,high=106,low=94,close=100)])
    monkeypatch.setattr(monitor,"recover_minutes",lambda a,s,d:d)
    monitor.reconcile_filled([row],asset,data,closed_before=t+60)
    assert row["status"]=="SL"
    assert row["resolved_at"]==t+60

def test_gap_never_advances_minute_cursor(monkeypatch):
    t=1700000040
    row=dict(mode="Forward paper",status="PENDING",filled=True,
             filled_at=t,minute_checked_until=t,timeframe="15M",side="Long",
             entry=100,stop=95,risk=5,tp2_price=110,signal_close=t)
    data=pd.DataFrame([dict(timestamp=t+60,open=100,high=111,low=99,close=110)])
    monkeypatch.setattr(monitor,"recover_minutes",lambda a,s,d:d)
    monitor.reconcile_filled([row],"BTC",data,closed_before=t+120)
    assert row["status"]=="PENDING"
    assert row["coverage_gap"]
    assert row["minute_checked_until"]==t


def test_legacy_monitor_only_updates_existing_bitstamp_positions(monkeypatch):
    t = 1700000040
    legacy = dict(mode="Forward paper", status="PENDING", filled=True,
                  filled_at=t, last_bar=t, minute_checked_until=t,
                  timeframe="15M", side="Short", entry=100, stop=105,
                  risk=5, tp2_price=90, signal_close=t)
    futures = dict(legacy, market="BINANCE_USDT_M_PERPETUAL")
    old = dict(legacy, status="EXPIRED")
    before = [dict(futures), dict(old)]
    frame = pd.DataFrame([dict(timestamp=t, open=100, high=101, low=89, close=91)])
    calls = []

    def recover(asset, start, source):
        calls.append((asset, start, source.empty))
        return frame

    monkeypatch.setattr(monitor, "recover_minutes", recover)
    rows = [legacy, futures, old]
    monitor.reconcile_legacy_positions(rows, "BTC")
    assert calls[0] == ("BTC", t, True)
    assert len(rows) == 3
    assert rows[1:] == before
    assert legacy["status"] == "TP2"
    assert legacy["execution_source"] == "Bitstamp closed 1m reconciliation"
