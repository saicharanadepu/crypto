"""Isolated paper margin estimate, not exchange liquidation parity."""
from decimal import Decimal as D

def margin_snapshot(entry, mark, quantity, margin, side, maintenance_rate, close_fee_rate):
    p,x,q,m,r,f=map(lambda v:D(str(v)),(entry,mark,quantity,margin,maintenance_rate,close_fee_rate))
    if not all(v.is_finite() for v in (p,x,q,m,r,f)) or min(p,x,q,m)<=0 or side not in (-1,1) or r<0 or f<0 or r+f>=1:
        raise ValueError("invalid margin inputs")
    pnl=side*(x-p)*q
    equity=m+pnl
    required=x*q*(r+f)
    liquidation=(side*p-m/q)/(D(side)-r-f)
    return dict(unrealized_pnl=pnl,margin_equity=equity,maintenance_required=required,
                liquidation_estimate=max(D(0),liquidation),liquidation_triggered=equity<=required)

def stop_precedes_liquidation(stop, snapshot, side):
    s=D(str(stop))
    if not s.is_finite() or s<=0 or side not in (-1,1):
        raise ValueError("invalid stop")
    return side*(s-snapshot["liquidation_estimate"])>0
