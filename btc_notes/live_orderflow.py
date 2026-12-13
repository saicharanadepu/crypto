"""Paper-research order flow accumulator. No exchange orders.
Single writer; consumers must reject incomplete buckets. Quantities in BTC.
"""
from dataclasses import dataclass, field
from math import isfinite

@dataclass
class Bucket:
    buy: float = 0.0
    sell: float = 0.0
    notional: float = 0.0
    count: int = 0
    complete: bool = False
    levels: dict = field(default_factory=dict)
    high: float = 0.0
    low: float = float('inf')

    def features(self):
        volume = self.buy + self.sell
        return dict(buy_volume=self.buy, sell_volume=self.sell,
                    delta=self.buy-self.sell, volume=volume,
                    vwap=self.notional/volume if volume else None,
                    imbalance=(self.buy-self.sell)/volume if volume else None,
                    count=self.count, complete=self.complete)

class OrderFlow:
    def __init__(self, retention=1440):
        if retention < 2:
            raise ValueError("retention must be >= 2")
        self.retention = retention
        self.buckets = {}
        self.last_id = None
        self.last_ms = None
        self.current = None
        self.clean = False

    def invalidate(self):
        self.clean = False
        if self.current in self.buckets:
            self.buckets[self.current].complete = False

    def ingest(self, event):
        if event.get("e") != "aggTrade" or event.get("s") != "BTCUSDT":
            return False
        a, stamp = int(event["a"]), int(event["T"])
        price, qty = float(event["p"]), float(event["q"])
        maker = event["m"]
        if not isinstance(maker, bool) or not all(isfinite(x) and x > 0 for x in (price, qty)) or stamp <= 0 or a < 0:
            raise ValueError("invalid aggregate trade")
        if self.last_id is not None and a <= self.last_id:
            return False
        if self.last_ms is not None and stamp < self.last_ms:
            self.invalidate()
            raise ValueError("out of order timestamp")
        minute = stamp // 60000
        contiguous = self.last_id is not None and a == self.last_id + 1
        if not contiguous:
            self.invalidate()
        if minute != self.current:
            if self.current is not None:
                self.buckets[self.current].complete = self.clean and contiguous
            self.clean = contiguous and self.current is not None and minute == self.current + 1
            self.current = minute
        b = self.buckets.setdefault(minute, Bucket())
        if maker:
            b.sell += qty
        else:
            b.buy += qty
        level = int(price // 10) * 10
        volumes = b.levels.setdefault(level, [0.0, 0.0])
        volumes[1 if maker else 0] += qty
        b.high = max(b.high, price)
        b.low = min(b.low, price)
        b.notional += price * qty
        b.count += 1
        self.last_id, self.last_ms = a, stamp
        while self.buckets and next(iter(self.buckets)) <= minute - self.retention:
            del self.buckets[next(iter(self.buckets))]
        return True

    def closed_features(self, start_minute, minutes):
        if minutes <= 0 or self.current is None or start_minute + minutes > self.current:
            return None
        rows = [self.buckets.get(k) for k in range(start_minute, start_minute+minutes)]
        if any(b is None or not b.complete for b in rows):
            return None
        return Bucket(sum(b.buy for b in rows), sum(b.sell for b in rows),
                      sum(b.notional for b in rows), sum(b.count for b in rows), True).features()

    def cumulative_delta(self, start_minute, end_minute):
        """CVD relative to an explicit anchor, only over complete closed minutes."""
        if end_minute <= start_minute:
            return None
        features = self.closed_features(start_minute, end_minute-start_minute)
        return None if features is None else features["delta"]
