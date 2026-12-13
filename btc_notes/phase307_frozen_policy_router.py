"""Frozen strategy policy routing. Paper only; no signal or order submission."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Policy:
    side: int
    entry_mode: str
    exit_policy: str
    trail: str
    reference_minutes: int = 15
    experimental: bool = False

# Source: phase307.py policies and double_top_frozen.json.
# Bull variants remain distinct; caller must select the archived configuration.
POLICIES = {
    "1:profit:imb_regime_5m:bal_none_60_0.35_0.25_0": Policy(1,"breakout","profit:volume","bal_none_60_0.35_0.25_0"),
    "1:profit:imb_regime_momentum:bal_none_60_0.35_0.25_0": Policy(1,"breakout","profit:volume","bal_none_60_0.35_0.25_0"),
    "-1:profit:imb_cvd:loss_confirmed": Policy(-1,"breakout","profit:volume","loss_confirmed"),
    "frozen_double_top_30815": Policy(-1,"retest","momentum","none",experimental=True),
}

def resolve(config, minutes):
    if config not in POLICIES:
        raise ValueError("Unknown frozen configuration")
    if minutes != 15:
        raise ValueError("Non-reference timeframe requires explicit experimental adapter")
    return POLICIES[config]

def route_exit(config, minutes, flag_replay, double_top_replay, **inputs):
    p = resolve(config, minutes)
    if p.experimental:
        return double_top_replay(**inputs)
    return flag_replay(side=p.side, policy=p.exit_policy, trail=p.trail, **inputs)
