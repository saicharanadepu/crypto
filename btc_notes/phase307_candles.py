"""Aggregate canonical one-minute candles; timestamps are UTC opening milliseconds."""
from datetime import datetime, timezone
import math

MINUTE = 60000
DAY = 1440 * MINUTE

def bounds(ts, tf):
    if tf in ("1M","3M"):
        d = datetime.fromtimestamp(ts/1000, timezone.utc)
        width = int(tf[:-1])
        index = d.year*12+d.month-1
        start = index-index%width
        def stamp(i):
            return int(datetime(i//12,i%12+1,1,tzinfo=timezone.utc).timestamp()*1000)
        return stamp(start),stamp(start+width)
    units = {"m":MINUTE,"h":60*MINUTE,"d":DAY,"w":7*DAY}
    width = int(tf[:-1])*units[tf[-1]]
    if width <= 0:
        raise ValueError("invalid timeframe")
    anchor = 4*DAY if tf.endswith("w") else 0
    start = (ts-anchor)//width*width+anchor
    return start,start+width

def aggregate(rows, tf, as_of_ms):
    groups = {}
    seen = set()
    for row in rows:
        t = int(row["timestamp"])
        if t%MINUTE or t in seen:
            raise ValueError("unaligned or duplicate minute")
        seen.add(t)
        if t+MINUTE > as_of_ms:
            continue
        o,h,l,c,v = (float(row[k]) for k in ("open","high","low","close","volume"))
        if not all(math.isfinite(x) for x in (o,h,l,c,v)) or not 0<l<=min(o,c)<=max(o,c)<=h or v<0:
            raise ValueError("invalid OHLCV")
        start,end = bounds(t,tf)
        if end <= as_of_ms:
            groups.setdefault((start,end),[]).append((t,o,h,l,c,v))
    result = []
    for (start,end), bars in sorted(groups.items()):
        bars.sort()
        if len(bars)!=(end-start)//MINUTE or any(b[0]!=start+i*MINUTE for i,b in enumerate(bars)):
            continue
        result.append(dict(timestamp=start,close_time=end,open=bars[0][1],
            high=max(b[2] for b in bars),low=min(b[3] for b in bars),
            close=bars[-1][4],volume=sum(b[5] for b in bars)))
    return result

def latest_closed(bars, decision_ms):
    return max((b for b in bars if b["close_time"]<=decision_ms),
               key=lambda b:b["close_time"],default=None)
