"""Paper-only linear futures calculations; liquidation and funding not modeled here."""
from decimal import Decimal as D
from .phase307_capital import LEVERAGE
FEE=D("0.0005")
SLIP=D("0.0002")

def size(equity, price, stop, side, risk_fraction):
    e,p,s,r=map(lambda x:D(str(x)),(equity,price,stop,risk_fraction))
    if not all(x.is_finite() for x in (e,p,s,r)) or side not in (-1,1) or min(e,p,s,r)<=0 or r>1:
        raise ValueError("invalid sizing inputs")
    entry=p*(1+side*SLIP)
    exit=s*(1-side*SLIP)
    loss=side*(entry-exit)+FEE*(entry+exit)
    if side*(entry-s)<=0 or loss<=0:
        raise ValueError("invalid structural stop")
    cap=e/(entry/LEVERAGE+FEE*(entry+max(entry,exit)))
    qty=min(cap,e*r/loss)
    return dict(quantity=qty,entry=entry,margin=qty*entry/LEVERAGE,entry_fee=qty*entry*FEE,planned_loss=qty*loss)

def realized(entry, exit_quote, quantity, side):
    p,x,q=map(lambda v:D(str(v)),(entry,exit_quote,quantity))
    if not all(v.is_finite() and v>0 for v in (p,x,q)) or side not in (-1,1):
        raise ValueError("invalid fill")
    x=x*(1-side*SLIP)
    gross=side*(x-p)*q
    fees=(p+x)*q*FEE
    return dict(exit=x,gross=gross,fees=fees,net=gross-fees)
