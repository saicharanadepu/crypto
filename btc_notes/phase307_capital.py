"""Paper-only capital policy; no exchange execution."""
from decimal import Decimal
INITIAL_EQUITY = Decimal("100")
LEVERAGE = Decimal("10")
REAL_ENABLED = False

def position_quantity(entry, equity=INITIAL_EQUITY, margin=None):
    entry, equity = Decimal(str(entry)), Decimal(str(equity))
    margin = equity if margin is None else Decimal(str(margin))
    if not all(x.is_finite() for x in (entry,equity,margin)) or entry<=0 or equity<=0 or margin<=0 or margin>equity:
        raise ValueError("invalid paper capital or price")
    return margin*LEVERAGE/entry
