"""Pure paper lifecycle; persist state atomically with ledger revision."""
from decimal import Decimal as D
from .phase307_risk import realized

def close_fraction(state, quote, fraction, reason):
    s=dict(state)
    f=D(str(fraction))
    remaining=D(s["remaining"])
    if not f.is_finite() or not 0<f<=1 or remaining<=0:
        raise ValueError("invalid exit")
    qty=remaining*f
    fill=realized(s["entry"],quote,qty,s["side"])
    s["remaining"]=str(remaining-qty)
    s["net"]=str(D(s.get("net","0"))+fill["net"])
    s["fees"]=str(D(s.get("fees","0"))+fill["fees"])
    s["exits"]=[*s.get("exits",[]),dict(quantity=str(qty),reason=reason,**{k:str(v) for k,v in fill.items()})]
    s["closed"]=remaining==qty
    return s

def step(state, bar):
    s=dict(state)
    stamp=int(bar["timestamp"])
    if s.get("closed") or stamp<=int(s.get("last_bar",-1)):
        return s
    o,h,l,c=(D(str(bar[k])) for k in ("open","high","low","close"))
    if not all(v.is_finite() and v>0 for v in (o,h,l,c)) or not l<=min(o,c)<=max(o,c)<=h:
        raise ValueError("invalid candle")
    stop,target=D(s["stop"]),D(s["target"])
    side=s["side"]
    if side not in (1,-1):
        raise ValueError("invalid side")
    s["last_bar"]=stamp
    # Gap stop first; conservative stop priority when intrabar ordering unknown.
    if (o<=stop if side==1 else o>=stop):
        return close_fraction(s,o,1,"gap_stop")
    deadline=s.get("timeout_ms")
    if deadline is not None and stamp>=int(deadline):
        return close_fraction(s,o,1,"timeout")
    pending=s.pop("pending",None)
    if pending:
        s=close_fraction(s,o,pending["fraction"],pending["reason"])
        if s["closed"]:
            return s
    if (l<=stop if side==1 else h>=stop):
        return close_fraction(s,stop,1,"stop")
    if (h>=target if side==1 else l<=target):
        return close_fraction(s,target,1,"target")
    return s

def closed_equity(initial, closed_states):
    return D(str(initial))+sum((D(s["net"]) for s in closed_states if s.get("closed")),D(0))
