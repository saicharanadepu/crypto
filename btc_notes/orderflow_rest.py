"""Public market data only; no credentials or order endpoints."""
import json
import urllib.parse
import urllib.request
import urllib.error
import time

class BinanceTradePages:
    def __init__(self, timeout=15, min_interval=1.0):
        self.timeout = timeout
        self.min_interval = max(1.0, min_interval)
        self.last_request = 0.0

    def __call__(self, first_id, limit=1000):
        if first_id < 0 or not 1 <= limit <= 1000:
            raise ValueError("invalid trade page")
        wait = self.min_interval - (time.monotonic()-self.last_request)
        if wait > 0:
            time.sleep(wait)
        url = "https://fapi.binance.com/fapi/v1/aggTrades?" + urllib.parse.urlencode(
            dict(symbol="BTCUSDT", fromId=first_id, limit=limit))
        self.last_request = time.monotonic()
        # Fail closed on HTTP errors including rate limits and regional restrictions.
        with urllib.request.urlopen(url, timeout=self.timeout) as response:
            payload = json.load(response)
        if not isinstance(payload, list):
            raise ValueError("unexpected Binance response")
        return payload

    def first_at(self, timestamp_ms):
        if timestamp_ms < 0:
            raise ValueError("invalid timestamp")
        wait = self.min_interval - (time.monotonic()-self.last_request)
        if wait > 0:
            time.sleep(wait)
        url = "https://fapi.binance.com/fapi/v1/aggTrades?" + urllib.parse.urlencode(
            dict(symbol="BTCUSDT", startTime=timestamp_ms, endTime=timestamp_ms+59999, limit=1))
        self.last_request = time.monotonic()
        with urllib.request.urlopen(url, timeout=self.timeout) as response:
            payload = json.load(response)
        if not isinstance(payload, list) or not payload:
            return None
        return int(payload[0]["a"])
