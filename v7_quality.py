"""Point-in-time evidence quality, not a forecast probability."""
import math

def assess(observation, *, as_of, max_age, source_policy=None, observation_confidence=None):
    if max_age < 0:
        raise ValueError("Negative freshness window")
    def valid_score(value):
        return isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value) and 0 <= value <= 1
    source = observation.get("source")
    policy = (source_policy or {}).get(source)
    reliability = None
    if policy and policy.get("source") == source and policy.get("basis") and isinstance(policy.get("known_at"),int) and policy["known_at"] <= as_of:
        if valid_score(policy.get("reliability")):
            reliability = policy["reliability"]
    confidence = observation_confidence if valid_score(observation_confidence) else None
    observed, received = observation.get("observed"), observation.get("received")
    age = as_of-observed if isinstance(observed,int) else None
    causal = age is not None and age >= 0 and isinstance(received,int) and observed <= received <= as_of
    fresh = causal and age <= max_age
    eligible = bool(fresh and observation.get("status") == "ok" and observation.get("value") is not None and reliability is not None and confidence is not None)
    return {"source":source,"source_reliability":reliability,"observation_confidence":confidence,
            "age_seconds":age,"fresh":bool(fresh),"eligible":eligible,
            "quality_score":reliability*confidence if eligible else None,
            "score_type":"heuristic_evidence_quality_not_probability",
            "policy_basis":policy["basis"] if reliability is not None else None}
