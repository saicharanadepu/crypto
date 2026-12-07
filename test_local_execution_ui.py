import json
import sqlite3
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

def test_execution_cleanup(tmp_path):
    db=tmp_path/"results.sqlite3"
    payload=json.dumps({"cursor":0,"active":None,"trades":[],"batches":[]})
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE state(scope TEXT PRIMARY KEY,payload TEXT)")
        conn.execute("INSERT INTO state VALUES (?,?)",("unrelated-test-scope",payload))
    with patch("backtesting_lab.runner.DEFAULT_RESULTS",db):
        app=AppTest.from_file("backtesting_lab/app.py").run(timeout=30)
        assert not app.exception
        app.radio(key="cleanup_scope").set_value("All local execution results").run()
        assert not app.exception
        assert any(b.label=="Delete execution data" and b.disabled for b in app.button)
        app.checkbox(key="cleanup_confirm").check().run()
        assert not app.exception
        assert any(b.label=="Delete execution data" and not b.disabled for b in app.button)
        app.radio(key="cleanup_scope").set_value("Selected strategies and dates").run()
        assert not app.exception
        with sqlite3.connect(db) as conn:
            assert conn.execute("SELECT COUNT(*) FROM state").fetchone()[0]==1
        app.radio(key="cleanup_scope").set_value("All local execution results").run()
        assert not app.exception
        assert any(b.label=="Delete execution data" and b.disabled for b in app.button)
        app.checkbox(key="cleanup_confirm").check().run()
        next(b for b in app.button if b.label=="Delete execution data").click().run()
        assert not app.exception
        with sqlite3.connect(db) as conn:
            assert conn.execute("SELECT COUNT(*) FROM state").fetchone()[0]==0
