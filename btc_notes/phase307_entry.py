"""Closed-bar flag entry checks; 15m reference policy only."""
from math import isfinite

def flag_entry(bars, detection_index, upper, lower, side, mode, rule):
    if side not in (-1,1) or mode not in ("breakout","retest"):
        raise ValueError("unsupported policy")
    if not all(isfinite(v) for v in (upper,lower)) or upper<=lower:
        return None,"invalid_envelope"
    if detection_index<1 or detection_index>=len(bars):
        return None,"missing_detection"
    breakout=False
    edge=upper if side==1 else lower
    for k in range(detection_index,min(detection_index+50,len(bars))):
        c=bars.iloc[k]
        if (side==1 and c.close<lower) or (side==-1 and c.close>upper):
            return None,"invalidated"
        retest=breakout and mode=="retest" and (c.low<=edge<=c.close if side==1 else c.high>=edge>=c.close)
        crossed=c.close>edge if side==1 else c.close<edge
        if retest or (crossed and mode=="breakout"):
            passed,why=rule(k)
            if not passed:
                return None,why
            atr=float(c.atr)
            if not isfinite(atr) or atr<=0:
                return None,"invalid_atr"
            return dict(signal_index=k,entry_index=k+1,side=side,
                stop=lower-.5*atr if side==1 else upper+.5*atr,rr=2),"confirmed"
        if crossed:
            breakout=True
    return None,"expired" if len(bars)>=detection_index+50 else "waiting"

def entry_prices(signal, next_open, slip=.0002):
    side=signal["side"]
    entry=next_open*(1+side*slip)
    dist=side*(entry-signal["stop"])
    if not isfinite(entry) or entry<=0 or not isfinite(dist) or dist<=0 or dist/entry>.05:
        return None
    return dict(entry=entry,stop=signal["stop"],target=entry+side*signal["rr"]*dist)
