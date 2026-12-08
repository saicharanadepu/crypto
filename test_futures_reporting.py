from dashboard_state_v2 import performance, TradeSnapshot
def test_cancelled_orders_do_not_affect_performance():
    rows=[dict(setup_id=str(i),mode="Forward paper",status=status,filled=filled,side=side)
          for i,(status,filled,side) in enumerate([("TP2",True,"Long"),("SL",True,"Short"),("PENDING",True,"Short"),("CANCELLED",False,"Long"),("PENDING",False,"Long"),("TP3",True,"Long")])]
    result=performance(rows)
    assert (result["PASS"],result["FAIL"],result["OPEN"])==(2,1,1)
    assert result["exceptions"]["CANCELLED_UNFILLED"]==1
    assert abs(result["win_rate"]-200/3)<1e-8
    assert TradeSnapshot(tuple(rows)).counts()["short"]==1
    assert TradeSnapshot(tuple(rows)).counts()["long"]==0
