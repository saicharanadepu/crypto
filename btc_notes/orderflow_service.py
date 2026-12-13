"""Single-writer service for BTC paper research; recovery never mutates live cursor."""
from .live_orderflow import OrderFlow
from .orderflow_store import OrderFlowStore
from .orderflow_recovery import replay
from .orderflow_rest import BinanceTradePages

class OrderFlowService:
    def __init__(self, path=None, fetch_page=None, retention=1440, store=None):
        self.flow = OrderFlow(retention)
        if store is None and path is None:
            raise ValueError('Provide a storage adapter or SQLite path')
        self.store = store if store is not None else OrderFlowStore(path)
        self.fetch_page = fetch_page if fetch_page is not None else BinanceTradePages()

    def flush(self):
        return self.store.save(self.flow)

    def recover(self, first_id, start_minute, end_minute, max_pages=100):
        if end_minute <= start_minute:
            raise ValueError("invalid recovery window")
        historical, reached = replay(self.fetch_page, first_id,
            end_minute*60000, max_pages=max_pages,
            retention=max(self.flow.retention,end_minute-start_minute+2))
        if not reached or historical.closed_features(start_minute,end_minute-start_minute) is None:
            return False
        self.store.save(historical)
        return self.store.read(start_minute,end_minute) is not None

    def features(self, start_minute, end_minute):
        if end_minute <= start_minute:
            raise ValueError("invalid feature window")
        live = self.flow.closed_features(start_minute,end_minute-start_minute)
        if live is not None:
            return live
        rows = self.store.read(start_minute,end_minute)
        if rows is None:
            return None
        buy = sum(r[1] for r in rows)
        sell = sum(r[2] for r in rows)
        volume = buy+sell
        return dict(buy_volume=buy,sell_volume=sell,volume=volume,
            delta=buy-sell,vwap=sum(r[3] for r in rows)/volume if volume else None,
            imbalance=(buy-sell)/volume if volume else None,
            count=sum(r[4] for r in rows),complete=True)
