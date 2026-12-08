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


@pytest.mark.parametrize("side,stop,target", [("Long", 95, 110), ("Short", 105, 90)])
def test_checkpoint_fill_uses_minute_exit_order(monkeypatch, side, stop, target):
    import fresh_scan_loop_v2 as worker

    step = 900
    epoch = 1700000100
    frame = pd.DataFrame([
        dict(timestamp=t, open=100, high=120, low=80, close=100, volume=1)
        for t in range(epoch - 99 * step, epoch + step, step)
    ])
    direction = 1 if side == "Long" else -1
    minute = pd.DataFrame([dict(
        timestamp=epoch, open=100, close=100,
        high=111 if direction == 1 else 101, low=99 if direction == 1 else 89,
    )])
    row = dict(setup_id="prior", mode="Forward paper", status="PENDING",
               strategy="SMC01 Strict", timeframe="15M", side=side,
               pair="BTCUSD", filled=False, stop=stop, tp2_price=target,
               signal_close=epoch, market="BINANCE_USDT_M_PERPETUAL")
    monkeypatch.setattr(m, "MODELS", ())
    monkeypatch.setattr(m, "recover_futures_minutes", lambda a, s, data: data)
    monkeypatch.setattr(worker, "load_scope", lambda *args: ((epoch-step, epoch-step, 0), [row]))
    writes = []
    monkeypatch.setattr(worker, "commit_scope", lambda *args, **kwargs: writes.extend(args[-1]))

    assert worker.run_scope(None, "BTC", "15M", frame, {"1M": minute}, None, epoch+step) == 1
    assert len(writes) == 1
    assert writes[0]["status"] == "TP2"
    assert writes[0]["resolved_at"] == epoch + 60
    assert writes[0]["execution_source"] == "Binance Futures closed 1m reconciliation"


@pytest.mark.parametrize("step", m.FRAMES.values())
def test_checkpoint_history_prepends_exact_binance_intervals(monkeypatch, step):
    import altcoin_market_data as market

    last = 200 * step
    columns = ["timestamp", "open", "high", "low", "close", "volume"]
    recent = pd.DataFrame([[last+2*step, 1, 2, .5, 1, 10]], columns=columns)
    class Response:
        def raise_for_status(self):
            pass
        def json(self):
            return [[ts * 1000, 1, 2, .5, 1, 10] for ts in range(last-98*step, last+2*step, step)]
    def fetch(url, *, params, timeout):
        assert url == "https://fapi.binance.com/fapi/v1/klines"
        assert params["symbol"] == "BTCUSDT"
        assert params["interval"] == market.INTERVALS[step]
        assert params["endTime"] == (last+2*step)*1000-1
        return Response()
    monkeypatch.setattr(market.requests, "get", fetch)

    history = market.checkpoint_history("BTCUSDT", step, last, last+3*step, recent)
    assert history.timestamp.tolist() == list(range(last-98*step, last+3*step, step))


def test_paper_position_quote_uses_only_the_stored_venue(monkeypatch):
    import btc_reversal as view

    monkeypatch.setattr(view, "spot_quote", lambda asset: 102)
    monkeypatch.setattr(view, "legacy_paper_quote", lambda asset: 100)
    assert view.paper_position_quote({"pair": "BTCUSD"}, "BTC") == 100
    futures = {"market": "BINANCE_USDT_M_PERPETUAL", "contract": "BTCUSDT", "pair": "BTCUSD"}
    assert view.paper_position_quote(futures, "BTC") == 102
    assert view.paper_position_quote(futures, "BTCUSDT") == 102
    assert view.paper_position_quote(dict(futures, contract="ETHUSDT"), "BTC") is None
    assert view.paper_position_quote({"pair": "BTCUSDTUSD"}, "BTC") is None
