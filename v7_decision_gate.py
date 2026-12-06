"""Fail-closed decision input gate. Scores are heuristic, not probabilities."""
import math
from v7_quality import assess

def decision(store, specifications, *, as_of, source_policy, min_coverage=1.0):
    if not 0 < min_coverage <= 1:
        raise ValueError("Invalid minimum coverage")
    accepted, excluded, seen = [], [], set()
    for spec in specifications:
        key = (spec["series"], spec["source"])
        if key in seen:
            raise ValueError("Duplicate decision input")
        seen.add(key)
        row = store.latest(*key, spec["max_age"], as_of)
        quality = assess(row, as_of=as_of, max_age=spec["max_age"],
                         source_policy=source_policy,
                         observation_confidence=spec.get("confidence"))
        entry = {"series":key[0],"source":key[1],"status":row["status"],"quality":quality}
        if not quality["eligible"] or not quality["quality_score"]:
            excluded.append(entry)
            continue
        # Transform only eligible evidence; callers define the directional model.
        signal = spec["transform"](row["value"])
        if isinstance(signal,bool) or not isinstance(signal,(int,float)) or not math.isfinite(signal) or not -1 <= signal <= 1:
            excluded.append(dict(entry,status="invalid_signal"))
            continue
        accepted.append(dict(entry,signal=signal))
    coverage = len(accepted)/len(seen) if seen else 0.0
    score = None
    if accepted and coverage >= min_coverage:
        total = sum(e["quality"]["quality_score"] for e in accepted)
        score = sum(e["signal"]*e["quality"]["quality_score"] for e in accepted)/total
    return {"as_of":as_of,"coverage":coverage,"accepted":accepted,"excluded":excluded,
            "score":score,"status":"INSUFFICIENT_DATA" if score is None else "BULLISH" if score > 0 else "BEARISH" if score < 0 else "NEUTRAL",
            "score_type":"heuristic_direction_not_probability"}
