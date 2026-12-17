import json
import sqlite3
import datetime as dt
import pandas as pd
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

def test_embedded_leaderboard(tmp_path):
    db=tmp_path/"results.sqlite3"
    start=int(pd.Timestamp(dt.date.today()-dt.timedelta(days=30),tz="UTC").timestamp())
    end=int(pd.Timestamp(dt.date.today(),tz="UTC").timestamp())
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE state(scope TEXT PRIMARY KEY,payload TEXT)")
        for sid,rows in [("SMC01",[dict(status="TP2",net_r=2.)]*30+[dict(status="SL",net_r=-1.)]*20),("SMC02",[dict(status="SL",net_r=-1.)]*50)]:
            conn.execute("INSERT INTO state VALUES (?,?)",(f"BTC:1M:{sid}:{start}:{end}:warm-v4:direction-v2:1",json.dumps(dict(cursor=start,active=None,trades=rows,batches=[]))))
    with patch("backtesting_lab.app.DEFAULT_RESULTS",db):
        app=AppTest.from_string("from backtesting_lab.app import render\nrender()").run(timeout=30)
        assert not app.exception
        next(x for x in app.number_input if x.label=="Minimum resolved trades").set_value(0).run()
        threshold=next(x for x in app.number_input if x.label=="Minimum win rate %")
        threshold.set_value(0.).run()
        assert not app.exception
        frame=next(x.value for x in app.dataframe if "Rank" in x.value.columns)
        assert list(frame.Strategy)==["SMC01","SMC02"]
        next(x for x in app.checkbox if x.label=="Positive net R only").check().run()
        assert not app.exception
        frame=next(x.value for x in app.dataframe if "Rank" in x.value.columns)
        assert list(frame.Strategy)==["SMC01"]
