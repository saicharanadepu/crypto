"""Paper-only margin guard; requires explicit maintenance and mark-price inputs."""
from decimal import Decimal as D
from .phase307_margin import margin_snapshot, stop_precedes_liquidation
from .phase307_lifecycle import close_fraction

def snapshot(state, mark):
    remaining=D(str(state["remaining"]))
    initial=D(str(state["quantity"]))
    if initial<=0 or not 0<remaining<=initial:
        raise ValueError("invalid remaining position")
    margin=D(str(state["margin"]))*remaining/initial
    return margin_snapshot(state["entry"],mark,remaining,margin,state["side"],
        state["maintenance_rate"],state["close_fee_rate"])

def validate_entry(state, mark):
    m=snapshot(state,mark)
    return not m["liquidation_triggered"] and stop_precedes_liquidation(state["stop"],m,state["side"])

def mark_step(state, mark, timestamp):
    if state.get("closed") or timestamp<=state.get("last_mark",-1):
        return dict(state)
    s=dict(state)
    m=snapshot(s,mark)
    s["last_mark"]=timestamp
    s["margin_snapshot"]={k:str(v) if isinstance(v,D) else v for k,v in m.items()}
    if m["liquidation_triggered"]:
        s=close_fraction(s,mark,1,"estimated_liquidation")
        s.pop("pending",None)
    return s
