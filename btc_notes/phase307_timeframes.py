"""Approved timeframe roles; only 15m has historical frozen reference evidence."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Scope:
    setup: str
    entry: str
    direction: str
    context: str
    execution: str = "1m"

SCOPES = {s.setup:s for s in (
    Scope("1m","1m","5m","15m"),
    Scope("5m","1m","15m","1h"),
    Scope("15m","5m","1h","4h"),
    Scope("30m","5m","2h","8h"),
    Scope("1h","15m","4h","1d"),
    Scope("4h","1h","1d","1w"),
    Scope("6h","1h","1d","1w"),
    Scope("12h","4h","2d","1w"),
    Scope("1d","4h","1w","1M"),
    Scope("1w","1d","1M","3M"),
)}
STRATEGIES = {"bull_flag":"BUY","bear_flag":"SELL","double_top":"SELL"}

def configurations():
    return tuple(dict(id=f"{name}:{tf}", strategy=name, side=side,
        scope=scope, reference=(tf=="15m"),
        experimental=(tf!="15m" or name=="double_top"),
        paper_enabled=False, real_enabled=False)
        for name,side in STRATEGIES.items() for tf,scope in SCOPES.items())
