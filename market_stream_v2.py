"""Shadow market feed. Quotes are indicative, never authoritative paper exits."""
import asyncio
import json
import math
import time
from dataclasses import dataclass

@dataclass(frozen=True)
class Quote:
    venue: str
    symbol: str
    price: float
    event_ms: int
    received: float

class QuoteCache:
    def __init__(self, orderflow=None):
        self.quotes = {}
        self.orderflow = orderflow
    def ingest(self, venue, event):
        if event.get("e") != "aggTrade":
            return False
        symbol = event["s"]
        price, stamp = float(event["p"]), int(event["T"])
        if not math.isfinite(price) or price <= 0 or stamp <= 0 or stamp > time.time()*1000+5000:
            return False
        key = (venue,symbol)
        previous = self.quotes.get(key)
        if previous and stamp < previous.event_ms:
            return False
        if self.orderflow is not None and venue == "binance-futures" and symbol == "BTCUSDT":
            try:
                self.orderflow.ingest(event)
            except (ValueError, KeyError, TypeError, OverflowError):
                self.orderflow.invalidate()
        self.quotes[key] = Quote(venue,symbol,price,stamp,time.monotonic())
        return True
    def get(self, venue, symbol, max_age=10):
        q = self.quotes.get((venue,symbol))
        if q and time.monotonic()-q.received <= max_age and time.time()*1000-q.event_ms <= max_age*1000:
            return q
        return None
    def invalidate(self, venue, symbols):
        if self.orderflow is not None and venue == "binance-futures" and "BTCUSDT" in symbols:
            self.orderflow.invalidate()
        for symbol in symbols:
            self.quotes.pop((venue,symbol),None)

async def stream_binance(symbols, cache, futures=False):
    import websockets
    symbols = sorted(set(s.upper() for s in symbols))
    if not symbols or len(symbols)>100 or any(not s.isascii() or not s.isalnum() for s in symbols):
        raise ValueError("Expected 1–100 exact Binance symbols per connection")
    venue = "binance-futures" if futures else "binance-spot"
    host = "wss://fstream.binance.com" if futures else "wss://stream.binance.com:9443"
    url = host+"/stream?streams="+"/".join(s.lower()+"@aggTrade" for s in symbols)
    delay = 1
    while True:
        try:
            async with websockets.connect(url,open_timeout=15,ping_interval=20,ping_timeout=20) as ws:
                while True:
                    raw = await asyncio.wait_for(ws.recv(),timeout=60)
                    event = json.loads(raw).get("data",{})
                    if event.get("s") in symbols and cache.ingest(venue,event):
                        delay = 1
        except (OSError, TimeoutError, websockets.exceptions.WebSocketException):
            cache.invalidate(venue,symbols)
            await asyncio.sleep(delay)
            delay = min(delay*2,60)
        finally:
            cache.invalidate(venue,symbols)
