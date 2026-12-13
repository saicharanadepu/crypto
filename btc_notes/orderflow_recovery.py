"""Replay historical futures aggTrades into an isolated accumulator.
Caller supplies a REST page fetcher and must merge only verified closed minutes.
"""
from .live_orderflow import OrderFlow

def replay(fetch_page, first_id, end_ms, max_pages=100, retention=1440):
    if first_id < 0 or max_pages < 1:
        raise ValueError("invalid replay bounds")
    flow = OrderFlow(retention)
    cursor = first_id
    for _ in range(max_pages):
        page = fetch_page(cursor, 1000)
        if not page:
            return flow, False
        for raw in page:
            aid = int(raw["a"])
            if aid != cursor:
                flow.invalidate()
                return flow, False
            event = dict(raw, e="aggTrade", s="BTCUSDT")
            flow.ingest(event)
            cursor += 1
            if int(raw["T"]) >= end_ms:
                return flow, True
    return flow, False

def verified_window(flow, start_minute, end_minute):
    """Return None unless every requested minute is finalized and complete."""
    return flow.closed_features(start_minute, end_minute-start_minute)
