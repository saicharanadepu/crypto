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

async def run():
    if os.environ.get("BTC_ORDERFLOW_ENABLED") != "1":
        raise RuntimeError("BTC orderflow worker not enabled")
    dsn = os.environ["PAPER_LEDGER_WRITE_DSN"]
    flow = OrderFlow()
    cache = QuoteCache(orderflow=flow)
    await asyncio.gather(stream_binance(["BTCUSDT"],cache,futures=True),persist(flow,dsn))

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())
