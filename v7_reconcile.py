"""Conservative reconciliation of comparable observations, not source attribution."""
import math
from itertools import combinations

def reconcile(entries, tolerances=None):
    tolerances = tolerances or {}
    conflicts, blocked = [], set()
    for a,b in combinations(entries,2):
        if a["series"] != b["series"] or a["source"] == b["source"]:
            continue
        if a["observed"] != b["observed"]:
            continue
        tolerance = tolerances.get(a["series"],0)
        if not isinstance(tolerance,(int,float)) or not math.isfinite(tolerance) or tolerance < 0:
            raise ValueError("Invalid conflict tolerance")
        x,y = a["value"],b["value"]
        numeric = all(isinstance(v,(int,float)) and not isinstance(v,bool) for v in (x,y))
        reason = None
        if a["unit"] != b["unit"]:
            reason = "unit_mismatch"
        elif numeric and abs(x-y)>tolerance:
            reason = "numeric_disagreement"
        elif not numeric and x != y:
            reason = "structured_disagreement"
        if reason:
            conflicts.append({"series":a["series"],"reason":reason,"observations":[a,b]})
            blocked.update(( (a["series"],a["source"]), (b["series"],b["source"]) ))
    return conflicts,blocked
