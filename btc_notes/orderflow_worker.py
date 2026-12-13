"""Run separately from paper execution; public market data only."""
import asyncio
import logging
import os
from market_stream_v2 import QuoteCache, stream_binance
from .live_orderflow import OrderFlow
from .orderflow_pg import PostgresOrderFlowStore

async def persist(flow, dsn):
    import psycopg
    while True:
        try:
            with psycopg.connect(dsn, autocommit=True, connect_timeout=10) as conn:
                store = PostgresOrderFlowStore(conn)
                store.initialize()
                while True:
                    store.save(flow)
                    await asyncio.sleep(15)
        except Exception:
            logging.exception("Orderflow persistence unavailable")
            await asyncio.sleep(15)

def recovery_cycle(dsn):
    import psycopg
    from .orderflow_gap_scan import recover_once
    with psycopg.connect(dsn, autocommit=True, connect_timeout=10) as conn:
        return recover_once(conn)

async def recover_periodically(dsn):
    while True:
        try:
            result = await asyncio.to_thread(recovery_cycle, dsn)
            logging.info("BTC orderflow recovery: %s", result)
        except Exception:
            logging.exception("BTC orderflow recovery failed")
        await asyncio.sleep(60)

async def run():
    if os.environ.get("BTC_ORDERFLOW_ENABLED") != "1":
        raise RuntimeError("BTC orderflow worker not enabled")
    dsn = os.environ["PAPER_LEDGER_WRITE_DSN"]
    flow = OrderFlow()
    cache = QuoteCache(orderflow=flow)
    await asyncio.gather(stream_binance(["BTCUSDT"],cache,futures=True),persist(flow,dsn),recover_periodically(dsn))

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())
