"""Context transport only: frozen strategy formulas belong in original modules."""
from .phase307_timeframes import SCOPES
from .phase307_candles import bounds

def closed_history(bars, tf, decision_ms, minimum):
    if minimum < 1:
        raise ValueError("minimum history must be positive")
    eligible = sorted((b for b in bars if b["close_time"] <= decision_ms),
                      key=lambda b:b["timestamp"])
    if len(eligible) < minimum:
        return None
    history = eligible[-minimum:]
    expected_end = bounds(decision_ms,tf)[0]
    if history[-1]["close_time"] != expected_end:
        return None
    for b in history:
        if bounds(b["timestamp"],tf) != (b["timestamp"],b["close_time"]):
            return None
    if any(a["close_time"] != b["timestamp"] for a,b in zip(history,history[1:])):
        return None
    return tuple(history)

def build_context(setup_tf, candles, decision_ms, required_history):
    scope = SCOPES[setup_tf]
    roles = dict(setup=scope.setup, entry=scope.entry,
                 direction=scope.direction, context=scope.context,
                 execution=scope.execution)
    result = {}
    missing = []
    for role,tf in roles.items():
        if role not in required_history:
            raise ValueError("explicit frozen history requirement missing: "+role)
        history = closed_history(candles.get(tf,()),tf,decision_ms,required_history[role])
        if history is None:
            missing.append(role)
        else:
            result[role] = history
    return dict(ready=not missing, missing=tuple(missing),
                decision_ms=decision_ms, timeframes=roles,
                histories=result if not missing else {})
