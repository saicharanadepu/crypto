"""Explicit paper-only configuration adapters for every approved setup scope."""
from dataclasses import dataclass
from .phase307_timeframes import configurations
from .phase307_frozen_specs import POLICIES, FLAG_COMMON

@dataclass(frozen=True)
class Adapter:
    id: str
    strategy: str
    side: str
    scope: object
    experimental: bool
    policy: object
    common: object
    paper_enabled: bool = False
    real_enabled: bool = False

def build_adapters():
    result = {}
    for c in configurations():
        name = c["strategy"]
        a = Adapter(c["id"], name, c["side"], c["scope"],
                    c["experimental"], POLICIES[name],
                    FLAG_COMMON if name != "double_top" else None)
        if a.id in result:
            raise ValueError("Duplicate configuration")
        result[a.id] = a
    if len(result) != 30:
        raise ValueError("Expected 30 independent configurations")
    return result

ADAPTERS = build_adapters()

def resolve_adapter(strategy, timeframe):
    return ADAPTERS[f"{strategy}:{timeframe}"]

def dispatch(strategy, timeframe, engines, **inputs):
    """Require an explicitly supplied compatible engine; never fall back."""
    adapter = resolve_adapter(strategy, timeframe)
    engine = engines[adapter.id]
    return engine(adapter=adapter, **inputs)
