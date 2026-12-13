"""Base Phase306 formulas; advanced extensions require separate parity tests."""
import pandas as pd
import numpy as np

def profile(rows):
    if not rows:
        return None
    levels = {}
    for row in rows:
        for key, pair in row[7].items():
            b = levels.setdefault(int(key), [0.,0.])
            b[0] += pair[0]
            b[1] += pair[1]
    if not levels:
        return None
    g = pd.DataFrame.from_dict(levels,orient="index",columns=["buy","sell"]).sort_index()
    g["volume"] = g.buy+g.sell
    v = g.volume.sum()
    if v <= 0:
        return None
    ranked = g.volume.sort_values(ascending=False)
    chosen = ranked.index[:np.searchsorted(ranked.cumsum().to_numpy(),.7*v)+1]
    return dict(buy=g.buy.sum(),sell=g.sell.sum(),volume=v,
        notional=sum(r[3] for r in rows),low=min(r[6] for r in rows),
        high=max(r[5] for r in rows),poc=g.volume.idxmax()+5,
        val=min(chosen),vah=max(chosen)+10,
        imbalance=(g.buy>=3*g.sell).sum()-(g.sell>=3*g.buy).sum())

def rolling_features(frame):
    """UTC DatetimeIndex, complete contiguous bars, session history from UTC midnight."""
    o = frame.copy()
    if not isinstance(o.index,pd.DatetimeIndex) or o.index.tz is None or not o.index.is_monotonic_increasing or not o.index.is_unique:
        raise ValueError("ordered unique timezone-aware bars required")
    o.index = o.index.tz_convert("UTC")
    o["delta"] = (o.buy-o.sell)/o.volume
    o["cvd"] = (o.buy-o.sell).cumsum()
    o["cvd_change"] = o.cvd.diff(3)
    o["rvol"] = o.volume/o.volume.shift().rolling(20).mean()
    day = o.index.floor("D")
    o["vwap"] = o.notional.groupby(day).cumsum()/o.volume.groupby(day).cumsum()
    return o
