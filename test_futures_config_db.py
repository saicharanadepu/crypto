import os
import pytest
import psycopg
from futures_paper_configuration import save_configuration, read_configuration, remove_configuration
from futures_config_worker_gate import exit_only_scopes

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="PostgreSQL integration service not configured")

def test_configuration_lifecycle():
    with psycopg.connect(os.environ["TEST_DATABASE_URL"]) as conn:
        active={"SOLUSDT"}
        def change(enabled,revision):
            save_configuration(conn,[dict(symbol="SOLUSDT",enabled=enabled,revision=revision)],active)
        change(False,None)
        change(True,0)
        with pytest.raises(RuntimeError):
            change(False,0)
        with conn.transaction():
            conn.execute("""INSERT INTO paper_trade_futures_v3
                (setup_id,asset,timeframe,strategy,side,mode,status,filled,signal_close,payload)
                SELECT id,'SOL','3M',id,'Long','Forward paper','PENDING',filled,100,
                '{"market":"BINANCE_USDT_M_PERPETUAL","status":"PENDING"}'::jsonb
                FROM (VALUES ('unfilled',false),('filled',true)) AS v(id,filled)""")
        change(False,1)
        with conn.transaction():
            assert conn.execute("SELECT setup_id,status FROM paper_trade_futures_v3 ORDER BY setup_id").fetchall()==[("filled","PENDING"),("unfilled","CANCELLED")]
            assert ("SOL","3M") in exit_only_scopes(conn)
        remove_configuration(conn,"SOLUSDT",2)
        assert read_configuration(conn)==[]
        with conn.transaction():
            assert conn.execute("SELECT count(*) FROM paper_trade_futures_v3").fetchone()[0]==2

def test_concurrent_disable_rejects_stale_entry():
    from futures_config_worker_gate import require_entry_permission
    from concurrent.futures import ThreadPoolExecutor
    import time
    dsn=os.environ["TEST_DATABASE_URL"]
    active={"LINKUSDT"}
    with psycopg.connect(dsn) as conn:
        save_configuration(conn,[dict(symbol="LINKUSDT",enabled=False,revision=None)],active)
        save_configuration(conn,[dict(symbol="LINKUSDT",enabled=True,revision=0)],active)
    def stale_worker():
        with psycopg.connect(dsn) as worker:
            with worker.transaction():
                with worker.cursor() as cur:
                    with pytest.raises(RuntimeError):
                        require_entry_permission(cur,"LINK",1,int(time.time())+60)
    with ThreadPoolExecutor(max_workers=1) as pool:
        with psycopg.connect(dsn) as admin:
            with admin.transaction():
                save_configuration(admin,[dict(symbol="LINKUSDT",enabled=False,revision=1)],active)
                future=pool.submit(stale_worker)
        future.result(timeout=10)
    with psycopg.connect(dsn) as conn:
        remove_configuration(conn,"LINKUSDT",2)

def test_reactivation_rejects_old_signal():
    from futures_config_worker_gate import require_entry_permission
    import time
    with psycopg.connect(os.environ["TEST_DATABASE_URL"]) as conn:
        active={"ADAUSDT"}
        for enabled,revision in [(False,None),(True,0),(False,1),(True,2)]:
            save_configuration(conn,[dict(symbol="ADAUSDT",enabled=enabled,revision=revision)],active)
        with conn.transaction():
            with conn.cursor() as cur:
                with pytest.raises(RuntimeError):
                    require_entry_permission(cur,"ADA",3,int(time.time())-86400)
                require_entry_permission(cur,"ADA",3,int(time.time())+60)

def test_checkpoint_resume_advances_once(monkeypatch):
    import sys, types, time
    from types import SimpleNamespace
    monkeypatch.setitem(sys.modules,"smc_monitor",types.SimpleNamespace(FRAMES={"3M":180}))
    from futures_checkpoint_init import resume_if_needed
    now=int(time.time())
    last=now//180*180-180
    frame=SimpleNamespace(timestamp=list(range(last-180*100,last+1,180)))
    with psycopg.connect(os.environ["TEST_DATABASE_URL"]) as conn:
        active={"AVAXUSDT"}
        save_configuration(conn,[dict(symbol="AVAXUSDT",enabled=False,revision=None)],active)
        with conn.transaction():
            conn.execute("INSERT INTO paper_scan_checkpoint_futures_v3(asset,timeframe,activation_epoch,last_closed_epoch) VALUES ('AVAX','3M',%s,%s)",(last-3600,last-3600))
        save_configuration(conn,[dict(symbol="AVAXUSDT",enabled=True,revision=0)],active)
        assert resume_if_needed(conn,"AVAX","3M",frame,now+2,1)
        with conn.transaction():
            assert conn.execute("SELECT last_closed_epoch,revision FROM paper_scan_checkpoint_futures_v3 WHERE asset='AVAX'").fetchone()==(last,2)
        assert not resume_if_needed(conn,"AVAX","3M",frame,now+2,1)
