import pytest
from backtesting_lab.historical_data import download, load

class Response:
    def __init__(self, rows): self.rows=rows
    def raise_for_status(self): pass
    def json(self): return {"data":{"ohlc":self.rows}}

class Session:
    def __init__(self, rows): self.rows=rows; self.calls=0
    def get(self,*args,**kwargs):
        self.calls+=1
        return Response(self.rows)

def candle(t):
    return dict(timestamp=str(t),open="100",high="102",low="99",close="101",volume="2")

def test_duplicate_and_resume(tmp_path,monkeypatch):
    monkeypatch.setattr("backtesting_lab.historical_data.time.sleep",lambda _:None)
    db=tmp_path/"history.db"
    s=Session([candle(60),candle(60),candle(120),candle(180)])
    result=download("BTC",60,180,db,session=s)
    assert result["complete"]
    assert list(load("BTC",60,180,db).timestamp)==[60,120]
    download("BTC",60,180,db,session=s)
    assert s.calls==1

def test_gap_blocks_and_resume_repairs(tmp_path,monkeypatch):
    monkeypatch.setattr("backtesting_lab.historical_data.time.sleep",lambda _:None)
    db=tmp_path/"history.db"
    assert download("ETH",60,240,db,session=Session([candle(60),candle(180)]))["missing"]==1
    with pytest.raises(ValueError,match="Incomplete"):
        load("ETH",60,240,db)
    assert download("ETH",60,240,db,session=Session([candle(120)]))["complete"]
    assert len(load("ETH",60,240,db))==3

def test_invalid_price(tmp_path):
    row=candle(60); row["high"]="90"
    with pytest.raises(ValueError,match="Invalid candle"):
        download("SOL",60,120,tmp_path/"history.db",session=Session([row]))

@pytest.mark.parametrize("asset,start,end",[("BAD",60,120),("BTC",61,120),("BTC",120,60)])
def test_invalid_bounds(tmp_path,asset,start,end):
    with pytest.raises(ValueError):
        download(asset,start,end,tmp_path/"history.db",session=Session([]))

def test_future_candle(tmp_path):
    with pytest.raises(ValueError,match="closed candles"):
        download("ZEC",60,999999999960,tmp_path/"history.db",session=Session([]))


def test_repair_requests_exact_disjoint_gaps(tmp_path,monkeypatch):
    monkeypatch.setattr("backtesting_lab.historical_data.time.sleep",lambda _:None)
    db=tmp_path/"history.db"
    download("BTC",60,420,db,session=Session([candle(60),candle(180),candle(360)]))
    class RecordingSession(Session):
        def __init__(self):
            super().__init__([candle(t) for t in range(60,420,60)])
            self.requests=[]
        def get(self,*args,**kwargs):
            self.requests.append(kwargs["params"])
            return super().get(*args,**kwargs)
    session=RecordingSession()
    progress=[]
    result=download("BTC",60,420,db,session=session,progress=progress.append)
    assert result["complete"]
    assert [(p["start"],p["end"],p["limit"]) for p in session.requests]==[(120,179,1),(240,359,2)]
    assert progress[0]==0.5 and progress[-1]==1.0
    assert progress==sorted(progress)
    assert list(load("BTC",60,420,db).timestamp)==list(range(60,420,60))
