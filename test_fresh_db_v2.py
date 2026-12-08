import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pytest
if not os.environ.get("FRESH_TEST_DSN"):
    pytest.skip("Dedicated PostgreSQL integration service not configured",allow_module_level=True)
if os.environ["FRESH_TEST_DSN"] != "postgresql://postgres:ci_only@localhost:5432/fresh_test":
    raise RuntimeError("Integration fixtures require isolated local CI database")
import psycopg
from fresh_persistence_v2 import persist_scan, StaleCheckpoint

@pytest.fixture
def db():
    dsn=os.environ["FRESH_TEST_DSN"]
    with psycopg.connect(dsn,autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS public.paper_trade_futures_v3, public.paper_scan_checkpoint_futures_v3, public.paper_trade_fresh_v2, public.paper_scan_checkpoint_fresh_v2")
        conn.execute("DO $$ BEGIN CREATE ROLE anon; EXCEPTION WHEN duplicate_object THEN NULL; END $$")
        conn.execute("DO $$ BEGIN CREATE ROLE authenticated; EXCEPTION WHEN duplicate_object THEN NULL; END $$")
        for path in ("fresh_trade_store_v2.sql","fresh_checkpoint_v2.sql","futures_ledger_v3.sql"):
            conn.execute(Path(path).read_text())
        conn.execute("INSERT INTO public.paper_scan_checkpoint_futures_v3(asset,timeframe,activation_epoch,last_closed_epoch) VALUES ('BTC','1M',60,60)")
        conn.execute("INSERT INTO public.paper_scan_checkpoint_fresh_v2(asset,timeframe,activation_epoch,last_closed_epoch) VALUES ('BTC','1M',60,60)")
    return dsn

def trade(**kw):
    return dict(dict(setup_id="a",market="BINANCE_USDT_M_PERPETUAL",asset="BTC",timeframe="1M",strategy="SMC01 model",side="Long",mode="Forward paper",status="PENDING",filled=True,signal_close=120),**kw)

def test_atomic_restart_reconcile(db):
    with psycopg.connect(db,autocommit=True) as c:
        persist_scan(c,"BTC","1M",0,120,[trade()])
        with pytest.raises(ValueError):
            persist_scan(c,"BTC","1M",1,180,[trade(status="SL"),trade(asset="ETH")])
    with psycopg.connect(db,autocommit=True) as c:
        assert c.execute("SELECT last_closed_epoch,revision FROM paper_scan_checkpoint_futures_v3").fetchone()==(120,1)
        assert c.execute("SELECT status,revision FROM paper_trade_futures_v3").fetchone()==("PENDING",0)
        persist_scan(c,"BTC","1M",1,120,[trade(status="TP2")],reconcile_only=True)
        assert c.execute("SELECT last_closed_epoch,revision FROM paper_scan_checkpoint_futures_v3").fetchone()==(120,2)
        assert c.execute("SELECT status,revision FROM paper_trade_futures_v3").fetchone()==("TP2",1)

def test_concurrent_checkpoint(db):
    def writer():
        with psycopg.connect(db,autocommit=True) as c:
            try:
                persist_scan(c,"BTC","1M",0,120,[trade()])
                return "committed"
            except StaleCheckpoint:
                return "stale"
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _:writer(),range(2)))==["committed","stale"]
    with psycopg.connect(db) as c:
        assert c.execute("SELECT count(*) FROM paper_trade_futures_v3").fetchone()==(1,)
        assert c.execute("SELECT revision FROM paper_scan_checkpoint_futures_v3").fetchone()==(1,)


def test_initializer_atomic_and_no_reset(db):
    from fresh_initialize_v2 import initialize
    with psycopg.connect(db,autocommit=True) as c:
        with pytest.raises(RuntimeError):
            initialize(c,[("ETH","1M",60,60)])
        assert c.execute("SELECT asset FROM paper_scan_checkpoint_fresh_v2").fetchall()==[("BTC",)]
        c.execute("DELETE FROM paper_scan_checkpoint_fresh_v2")
        with pytest.raises(psycopg.errors.CheckViolation):
            initialize(c,[("BTC","1M",60,60),("INVALID","1M",60,60)])
        assert c.execute("SELECT count(*) FROM paper_scan_checkpoint_fresh_v2").fetchone()==(0,)
        initialize(c,[("BTC","1M",60,60),("ETH","1M",60,60)])
        assert c.execute("SELECT count(*) FROM paper_scan_checkpoint_fresh_v2").fetchone()==(2,)
        with pytest.raises(RuntimeError):
            initialize(c,[("BTC","1M",120,120)])
        assert c.execute("SELECT DISTINCT last_closed_epoch FROM paper_scan_checkpoint_fresh_v2").fetchall()==[(60,)]
