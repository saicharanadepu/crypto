import pytest
from candle_cache_v2 import Candle, CandleCache, CoverageGap
from incremental_scan_v2 import plan_scan, run_incremental
from dashboard_state_v2 import TradeSnapshot, quote_health
from trade_lifecycle_v2 import audit_trades, apply_closed_bar, FRAMES

def candle(t):
    return Candle(t,100,102,98,100)

def test_cache_gap_recovery():
    cache=CandleCache()
    cache.merge("venue","BTC",60,[candle(0),candle(120)],now=180)
    with pytest.raises(CoverageGap):
        cache.read("venue","BTC",60,0,180)
    calls=[]
    def fetch(v,s,step,lo,hi):
        calls.append((v,s,lo,hi))
        return [candle(60)]
    assert len(cache.recover("venue","BTC",60,0,180,fetch,180))==3
    assert calls==[("venue","BTC",60,120)]
    with pytest.raises(CoverageGap):
        cache.read("other","BTC",60,0,180)

def test_open_candle_excluded():
    cache=CandleCache()
    cache.merge("v","BTC",60,[candle(60)],now=119)
    with pytest.raises(CoverageGap):
        cache.read("v","BTC",60,60,120)

def test_incremental_checkpoint():
    bars=[candle(t) for t in range(0,360,60)]
    writes=[]
    assert run_incremental(bars,60,180,lambda w:len(w),
        lambda old,new,result:writes.append((old,new,result)),warmup=2,window=3)==300
    assert writes==[(180,240,3),(240,300,3)]
    with pytest.raises(CoverageGap):
        plan_scan([candle(0),candle(120)],60,warmup=0)

def row(tf="1M",side="Long"):
    return dict(setup_id="a",mode="Forward paper",status="PENDING",filled=True,
        side=side,timeframe=tf,strategy="SMC01 model",signal_close=0,
        last_bar=-FRAMES[tf],entry=100,stop=99 if side=="Long" else 101,
        risk=1,tp1_price=101 if side=="Long" else 99,
        tp2_price=102 if side=="Long" else 98)

@pytest.mark.parametrize("tf",list(FRAMES))
@pytest.mark.parametrize("side",["Long","Short"])
def test_lifecycle_all_frames(tf,side):
    original=row(tf,side)
    result=apply_closed_bar(original,candle(0))
    assert result["status"]=="SL"
    assert result["same_bar_conflict"]
    assert original["status"]=="PENDING"
    assert apply_closed_bar(result,candle(FRAMES[tf]))==result

def test_dashboard_and_duplicate_audit():
    trade=row()
    assert TradeSnapshot((trade,)).counts()=={"long":1,"short":0,"closed":0}
    assert quote_health(trade,None)=="Live quote unavailable"
    assert audit_trades("BTC",[trade,dict(trade,setup_id="b")])["active_conflicts"]

@pytest.mark.parametrize("asset", ["BTC","ETH","SOL","ZEC"])
@pytest.mark.parametrize("tf", list(FRAMES))
@pytest.mark.parametrize("side", ["Long","Short"])
def test_structural_rr_rejection_never_fills(asset,tf,side):
    from smc_monitor import advance
    from types import SimpleNamespace
    sign=1 if side=="Long" else -1
    trade=dict(pair=asset+"USDT",side=side,status="PENDING",filled=False,
        signal_close=0,last_bar=-FRAMES[tf],version="liquidity-v1",
        stop=100-sign*2,tp1_price=100+sign*.2,tp2_price=100+sign*.5)
    advance(trade,SimpleNamespace(timestamp=0,open=100,high=100,low=100,close=100),FRAMES[tf])
    assert trade["status"]=="EXPIRED"
    assert trade["exit_reason"]=="STRUCTURAL_RR_AT_FILL"
    assert trade["filled"] is False
    assert not {"entry","filled_at","risk","qty","position_notional"}.intersection(trade)

@pytest.mark.parametrize("side",["Long","Short"])
def test_legacy_gap_replay(side):
    from trade_lifecycle_v2 import replay_legacy_gap
    from types import SimpleNamespace
    original=dict(row(side=side),status="GAP")
    bar=SimpleNamespace(timestamp=0,open=100,high=102,low=98,close=100)
    result=replay_legacy_gap(original,[bar])
    assert result["status"]=="SL"
    assert original["status"]=="GAP"
    with pytest.raises(ValueError):
        replay_legacy_gap(original,[])
    with pytest.raises(ValueError):
        replay_legacy_gap(original,[SimpleNamespace(timestamp=60)])


@pytest.mark.parametrize("asset",["BTC","ETH","SOL","ZEC"])
@pytest.mark.parametrize("tf",list(FRAMES))
def test_fresh_worker_scope(asset,tf,monkeypatch):
    import fresh_worker_adapter_v2 as worker
    step=FRAMES[tf]
    trade=dict(row(tf),pair=asset+"USD",signal_close=2*step)
    if (asset,tf)==("ZEC","1W"):
        with pytest.raises(ValueError):
            worker.normalize_trade(trade,asset,tf)
        assert set(worker.ACTIVE_SCOPES)=={(a,t) for a in ('BTC','ETH','SOL','ZEC') for t in FRAMES if (a,t)!=('ZEC','1W')}
        return
    writes=[]
    monkeypatch.setattr(worker,"persist_scan",lambda *args, **kwargs:writes.append(args))
    checkpoint=(step,step,7)
    worker.commit_scope(None,asset,tf,checkpoint,[2*step],[trade])
    assert writes[0][1:5]==(asset,tf,7,2*step)
    assert writes[0][5][0]["asset"]==asset
    assert writes[0][5][0]["market"]=="BINANCE_USDT_M_PERPETUAL"
    assert "asset" not in trade
    for epochs in ([],[3*step],[2*step,4*step],[2*step,2*step]):
        with pytest.raises(ValueError):
            worker.commit_scope(None,asset,tf,checkpoint,epochs,[trade])
    for bad in (dict(trade,pair="INVALID"),dict(trade,signal_close=0),
                dict(trade,signal_close=4*step),dict(trade,mode="Backtest")):
        with pytest.raises(ValueError):
            worker.commit_scope(None,asset,tf,checkpoint,[2*step],[bad])
    assert len(writes)==1
    worker.commit_scope(None,asset,tf,checkpoint,[2*step],[dict(trade,signal_close=3*step)])
    assert len(writes)==2


def test_fresh_dashboard_counts():
    from fresh_dashboard_v2 import summarize
    rows=[dict(row(),setup_id=str(i),status=s,filled=f,side=d)
          for i,(s,f,d) in enumerate([("TP2",True,"Long"),("SL",True,"Short"),
          ("PENDING",True,"Long"),("PENDING",False,"Short"),("EXPIRED",True,"Long"),
          ("GAP",True,"Short")])]
    assert summarize(rows)==dict(PASS=1,FAIL=1,OPEN=1,win_rate=50,
                                excluded_terminal={"EXPIRED":1,"GAP":1})
    assert summarize(rows,"Long")["win_rate"]==100
    assert summarize(rows,"Short")["OPEN"]==0
    assert summarize([])["win_rate"] is None
    with pytest.raises(ValueError):
        summarize(rows+[rows[0]])


@pytest.mark.parametrize("side",["Long","Short"])
def test_recovered_minutes_cannot_leak_future(side,monkeypatch):
    import pandas as pd
    import smc_monitor as monitor
    trade=dict(row("1M",side),filled_at=0)
    future=pd.DataFrame([dict(timestamp=0,open=100,high=100,low=100,close=100),
                         dict(timestamp=60,open=100,high=103,low=97,close=100)])
    monkeypatch.setattr(monitor,"recover_minutes",lambda *args:future)
    monitor.reconcile_filled([trade],"BTC",future.iloc[:1],closed_before=60)
    assert trade["status"]=="PENDING"
    assert trade["minute_checked_until"]==60
    monitor.reconcile_filled([trade],"BTC",future,closed_before=120)
    assert trade["status"]=="SL"
    assert trade["resolved_at"]==120


def test_fresh_dashboard_matrix_groups_only_filled_forward_trades():
    from fresh_dashboard_v2 import summarize_matrix
    rows=[
        dict(row("1M","Long"),setup_id="a",asset="BTC",mode="Forward paper",filled=True,status="TP2"),
        dict(row("1M","Long"),setup_id="b",asset="BTC",mode="Forward paper",filled=True,status="SL"),
        dict(row("5M","Short"),setup_id="c",asset="ETH",mode="Forward paper",filled=True,status="PENDING"),
        dict(row("1M","Long"),setup_id="d",asset="SOL",mode="Forward paper",filled=False,status="PENDING"),
    ]
    matrix=summarize_matrix(rows)
    assert matrix["BTC|1M|Long"]["PASS"]==1
    assert matrix["BTC|1M|Long"]["FAIL"]==1
    assert matrix["BTC|1M|Long"]["win_rate"]==50
    assert matrix["ETH|5M|Short"]["OPEN"]==1
    assert "SOL|1M|Long" not in matrix


def test_legacy_scan_guard_rejects_duplicate_ids_and_active_strategy_conflicts():
    from smc_monitor import validate_active_ledger
    base=dict(setup_id="a",timeframe="15M",mode="Forward paper",
              status="PENDING",strategy="SMC12 Breaker block retest",side="Long")
    validate_active_ledger([base],"BTC","15M","Forward paper")
    with pytest.raises(ValueError,match="duplicate setup_id"):
        validate_active_ledger([base,dict(base)],"BTC","15M","Forward paper")
    second=dict(base,setup_id="b",side="Short")
    with pytest.raises(ValueError,match="multiple pending setups"):
        validate_active_ledger([base,second],"BTC","15M","Forward paper")
    closed=dict(base,setup_id="c",status="SL")
    validate_active_ledger([base,closed],"BTC","15M","Forward paper")
    other_tf=dict(base,setup_id="d",timeframe="1H")
    validate_active_ledger([base,other_tf],"BTC","15M","Forward paper")


def test_legacy_production_performance_uses_filled_only_and_three_outcomes():
    from dashboard_state_v2 import performance
    rows=[
        dict(setup_id="1",mode="Forward paper",filled=True,status="TP2"),
        dict(setup_id="2",mode="Forward paper",filled=True,status="SL"),
        dict(setup_id="3",mode="Forward paper",filled=True,status="PENDING"),
        dict(setup_id="4",mode="Forward paper",filled=False,status="PENDING"),
        dict(setup_id="5",mode="Forward paper",filled=True,status="GAP"),
        dict(setup_id="6",mode="Forward paper",filled=True,status="EXPIRED"),
        dict(setup_id="7",mode="Historical replay",filled=True,status="TP2"),
    ]
    assert performance(rows)=={
        "PASS":1,"FAIL":1,"OPEN":1,"win_rate":50.0,
        "exceptions":{"UNFILLED_ENTRY":1,"GAP":1,"EXPIRED":1}}
    with pytest.raises(ValueError,match="Duplicate setup_id"):
        performance(rows+[rows[0]])


@pytest.mark.parametrize("filled",[True,False])
def test_gap_reconciliation_replays_contiguous_closed_minutes(filled,monkeypatch):
    import pandas as pd
    import smc_monitor as monitor
    trade=dict(setup_id="gap-1",pair="BTCUSD",asset="BTC",timeframe="1M",
        strategy="SMC01 Strict",side="Long",mode="Forward paper",
        signal_close=60,status="GAP",filled=filled,stop=99,tp2_price=102,
        tp1=False,tp2=False,tp3=False,sl=False)
    if filled:
        trade.update(last_bar=0,filled_at=0,entry=100,risk=1,
                     tp1_price=101,tp3_price=103)
    else:
        trade.update(reference_entry=100)
    candles=pd.DataFrame([
        dict(timestamp=60,open=100,high=100.5,low=99.5,close=100),
        dict(timestamp=120,open=100,high=100.5,low=99.5,close=100),
    ])
    monkeypatch.setattr(monitor,"recover_minutes",lambda asset,start,data:candles)
    result=monitor.reconcile_gap_rows([trade],"BTC",candles)
    assert result["replayed"]==2
    assert result["still_gapped"]==0
    assert trade["status"]=="PENDING"
    assert trade["last_bar"]==120
    assert trade["filled"] is True
    assert "coverage_gap" not in trade


def test_gap_reconciliation_never_guesses_across_missing_minute(monkeypatch):
    import pandas as pd
    import smc_monitor as monitor
    trade=dict(setup_id="gap-2",pair="BTCUSD",timeframe="1M",
        strategy="SMC01 Strict",side="Long",mode="Forward paper",
        signal_close=60,last_bar=0,status="GAP",filled=True,
        filled_at=0,entry=100,stop=99,risk=1,tp1_price=101,
        tp2_price=102,tp3_price=103)
    candles=pd.DataFrame([dict(timestamp=120,open=100,high=100,low=100,close=100)])
    monkeypatch.setattr(monitor,"recover_minutes",lambda asset,start,data:candles)
    result=monitor.reconcile_gap_rows([trade],"BTC",candles)
    assert result["replayed"]==0
    assert result["still_gapped"]==1
    assert trade["status"]=="GAP"
    assert trade["last_bar"]==0
    assert trade["coverage_gap"] is True


def test_gap_reconciliation_resolves_stop_from_verified_minute(monkeypatch):
    import pandas as pd
    import smc_monitor as monitor
    trade=dict(setup_id="gap-3",pair="ETHUSD",timeframe="1M",
        strategy="SMC01 Strict",side="Long",mode="Forward paper",
        signal_close=60,last_bar=0,status="GAP",filled=True,
        filled_at=0,entry=100,stop=99,risk=1,tp1_price=101,
        tp2_price=102,tp3_price=103)
    candles=pd.DataFrame([dict(timestamp=60,open=100,high=100,low=98,close=98)])
    monkeypatch.setattr(monitor,"recover_minutes",lambda asset,start,data:candles)
    result=monitor.reconcile_gap_rows([trade],"ETH",candles)
    assert result["resolved"]==1
    assert trade["status"]=="SL"
    assert trade["exit_reason"]=="SL"
    assert trade["resolved_at"]==120


@pytest.mark.parametrize("side,stop,target,price,expected",[
    ("Long",99,102,99,"STOP_CROSSED"),("Long",99,102,102,"TARGET_CROSSED"),
    ("Short",101,98,101,"STOP_CROSSED"),("Short",101,98,98,"TARGET_CROSSED"),
    ("Long",99,102,100,"LIVE"),("Short",101,98,None,"QUOTE_UNAVAILABLE"),
    ("Long",99,102,float("nan"),"QUOTE_UNAVAILABLE"),
])
def test_live_quote_does_not_mutate_ledger(side,stop,target,price,expected):
    from btc_reversal import paper_quote_state
    trade=dict(entry=100,stop=stop,tp2_price=target,status="PENDING",filled=True)
    before=trade.copy()
    assert paper_quote_state(trade,price,side)==expected
    assert trade==before


@pytest.mark.parametrize("side",["Long","Short"])
@pytest.mark.parametrize("outcome",["SL","TP2"])
def test_minute_reconciliation_chronological_exit(side,outcome,monkeypatch):
    import pandas as pd
    import smc_monitor as monitor
    trade=dict(row("15M",side),filled_at=0)
    trade["last_bar"]=-900
    high,low=(103,100) if (side=="Long")== (outcome=="TP2") else (100,97)
    candles=pd.DataFrame([
        dict(timestamp=60,open=100,high=103,low=97,close=100),
        dict(timestamp=0,open=100,high=high,low=low,close=100)])
    monkeypatch.setattr(monitor,"recover_minutes",lambda *args:candles)
    monitor.reconcile_filled([trade],"BTC",candles,closed_before=120)
    assert trade["status"]==outcome
    assert trade["resolved_at"]==60
    assert trade["entry"]==100

def test_minute_reconciliation_flags_trailing_gap(monkeypatch):
    import pandas as pd
    import smc_monitor as monitor
    trade=dict(row("1M","Long"),filled_at=0)
    candles=pd.DataFrame([dict(timestamp=0,open=100,high=100,low=100,close=100)])
    monkeypatch.setattr(monitor,"recover_minutes",lambda *args:candles)
    monitor.reconcile_filled([trade],"BTC",candles,closed_before=120)
    assert trade["status"]=="PENDING"
    assert trade["minute_checked_until"]==60
    assert trade["coverage_gap"] is True


@pytest.mark.parametrize("tf",list(FRAMES))
def test_production_scan_coverage_guard(tf):
    import pandas as pd
    from smc_monitor import validate_scan_coverage
    step=FRAMES[tf]
    stamps=[i*step for i in range(102)]
    frame=pd.DataFrame({"timestamp":stamps})
    assert validate_scan_coverage(frame,step,stamps[99],now=102*step)==stamps
    with pytest.raises(ValueError,match="Missing or duplicate"):
        validate_scan_coverage(frame.drop(index=100),step,stamps[99])
    with pytest.raises(ValueError,match="Missing or duplicate"):
        validate_scan_coverage(pd.concat([frame,frame.tail(1)]),step,stamps[99])
    with pytest.raises(ValueError,match="checkpoint continuity"):
        validate_scan_coverage(frame,step,-2*step)
    with pytest.raises(ValueError,match="Developing"):
        validate_scan_coverage(frame,step,stamps[99],now=102*step-1)


@pytest.mark.parametrize("tf",list(FRAMES))
@pytest.mark.parametrize("side",["Long","Short"])
def test_shared_dashboard_counts(tf,side):
    from dashboard_state_v2 import outcome_label,performance
    from btc_reversal import paper_history_counts
    rows=[dict(row(tf,side),setup_id=str(i),status=status,filled=filled,tp2=False,sl=False)
          for i,(status,filled) in enumerate([("TP2",True),("SL",True),("PENDING",True),("EXPIRED",True),("PENDING",False)])]
    assert [outcome_label(x) for x in rows]==["PASS","FAIL","OPEN","EXPIRED",None]
    assert paper_history_counts(rows,"SMC01",side,tf)==(4,1,1,1,1)
    assert performance(rows)["win_rate"]==50
