"""Shadow closed-candle cache; never substitutes candles across venues."""
from collections import OrderedDict
from dataclasses import dataclass
import math
import time

@dataclass(frozen=True)
class Candle:
    timestamp: int
    open: float
    high: float
    low: float
    close: float

class CoverageGap(ValueError):
    pass

class CandleCache:
    def __init__(self, max_series=256, max_bars=2000):
        if min(max_series,max_bars)<1:
            raise ValueError("Positive cache limits required")
        self.max_series=max_series
        self.max_bars=max_bars
        self.series=OrderedDict()

    def merge(self, venue, symbol, step, bars, now=None):
        now=time.time() if now is None else now
        if step<=0:
            raise ValueError("Invalid interval")
        key=(venue,symbol,step)
        merged=dict(self.series.get(key,{}))
        for bar in bars:
            values=(bar.open,bar.high,bar.low,bar.close)
            if not all(math.isfinite(v) and v>0 for v in values):
                raise ValueError("Invalid OHLC")
            if bar.low>min(bar.open,bar.close) or bar.high<max(bar.open,bar.close):
                raise ValueError("Invalid OHLC range")
            if bar.timestamp+step>now:
                continue
            if bar.timestamp in merged and merged[bar.timestamp]!=bar:
                raise ValueError("Conflicting closed candle")
            merged[bar.timestamp]=bar
        self.series[key]=dict(sorted(merged.items())[-self.max_bars:])
        self.series.move_to_end(key)
        while len(self.series)>self.max_series:
            self.series.popitem(last=False)

    def read(self, venue, symbol, step, start, end):
        if step<=0 or end<start or (end-start)%step:
            raise ValueError("Invalid requested range")
        data=self.series.get((venue,symbol,step),{})
        if (end-start)//step>self.max_bars:
            raise CoverageGap("Range exceeds cache capacity")
        result=[]
        for stamp in range(start,end,step):
            if stamp not in data:
                raise CoverageGap(f"Missing closed candle: {stamp}")
            result.append(data[stamp])
        return result

    def recover(self, venue, symbol, step, start, end, fetch, now=None):
        """Fetch missing contiguous ranges through an exact-venue adapter."""
        if step<=0 or end<start or (end-start)%step or (end-start)//step>self.max_bars:
            raise ValueError("Invalid recovery range")
        data=self.series.get((venue,symbol,step),{})
        missing=[t for t in range(start,end,step) if t not in data]
        ranges=[]
        for t in missing:
            if ranges and ranges[-1][1]==t:
                ranges[-1]=(ranges[-1][0],t+step)
            else:
                ranges.append((t,t+step))
        for lo,hi in ranges:
            self.merge(venue,symbol,step,fetch(venue,symbol,step,lo,hi),now)
        return self.read(venue,symbol,step,start,end)
