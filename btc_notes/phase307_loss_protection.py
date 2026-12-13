"""Reference 15m protection predicates; execution must occur at next minute open."""
from math import isfinite

def loss_protection(pattern, age_minutes, close_r, peak_close, flags,
                    partial=False, pending=False, closed_15m=False):
    if not closed_15m or pending:
        return None
    if not all(isfinite(v) for v in (age_minutes,close_r,peak_close)) or age_minutes<=0:
        raise ValueError("invalid trade state")
    keys=("loss_structure","loss_momentum","loss_flow") if pattern=="bull_flag" else ("loss_structure","loss_micro","loss_flow") if pattern=="bear_flag" else ()
    if not keys:
        raise ValueError("unsupported pattern")
    if any(k not in flags or flags[k] is None or flags[k] not in (True,False) for k in keys):
        return None
    if pattern=="bull_flag":
        if not partial and age_minutes<=60 and peak_close<.25 and -.9<close_r<=-.35 and sum(bool(flags[k]) for k in keys)>=2:
            return dict(action="partial",fraction=.25,reason="balanced_loss",execute="next_minute_open")
    elif -.9<close_r<=-.25 and all(bool(flags[k]) for k in keys):
        return dict(action="exit",fraction=1.,reason="loss_confirmed",execute="next_minute_open")
    return None
