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
