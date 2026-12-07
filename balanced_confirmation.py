"""Closed-bar secondary evidence for balanced paper-research strategies.
Not a standalone signal generator. Preserve strategy-specific primary triggers.
"""
import math

VERSION = "balanced-v1"
# Evidence must not simply repeat the primary trigger.
REQUIRED = {
    "SMC10": ("structure", "momentum"),
    "SMC12": ("structure", "volume"),
    "SMC14": ("structure", "sweep"),
    "SMC15": ("structure", "momentum"),
    "SMC16": ("structure", "displacement"),
    "SMC18": ("structure", "volume"),
}

def evidence(d, side):
    if side not in (1, -1) or len(d) < 25:
        return frozenset()
    h, l = (d.high, d.low) if side == 1 else (-d.low, -d.high)
    c, o = side*d.close, side*d.open
    result = set()
    # Recent close through a preceding local range, still held at signal.
    for i in range(len(d)-5, len(d)):
        level = h.iloc[i-10:i].max()
        if c.iloc[i-1] <= level < c.iloc[i] and c.iloc[-1] > level:
            result.add("structure")
        floor = l.iloc[i-10:i].min()
        if l.iloc[i] < floor < c.iloc[i] and c.iloc[-1] > floor:
            result.add("sweep")
    base = float(d.volume.iloc[-21:-1].median())
    if math.isfinite(base) and base > 0 and d.volume.iloc[-1] >= 1.2*base:
        result.add("volume")
    atr = float((h-l).iloc[-15:-1].mean())
    if math.isfinite(atr) and atr > 0 and c.iloc[-1]-o.iloc[-1] >= .8*atr:
        result.add("displacement")
    delta = c.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    rsi = 100*gain/(gain+loss)
    if rsi.iloc[-1] > 50 and rsi.iloc[-1] > rsi.iloc[-2]:
        result.add("momentum")
    return frozenset(result)

def secondary_confirmation(sid, d, side):
    """Return acceptance and matching evidence; unlisted models retain native rules."""
    required = REQUIRED.get(sid)
    if required is None:
        return True, ()
    matched = tuple(sorted(evidence(d, side).intersection(required)))
    return bool(matched), matched
