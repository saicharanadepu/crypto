"""Pure notification contract; does not place trades or change strategy decisions."""
from math import isfinite

def preentry(setup):
    if setup.get("asset")!="BTC" or setup.get("timeframe")!="15m":
        return None
    if setup.get("status")!="waiting_final_confirmation" or not setup.get("valid"):
        return None
    if not all(setup.get(k) for k in ("configuration","setup_id","pattern","remaining_confirmation")):
        return None
    side=setup.get("side")
    if side not in ("BUY","SELL"):
        return None
    prices=[float(setup[k]) for k in ("price","entry","stop","target")]
    if not all(isfinite(p) and p>0 for p in prices):
        return None
    price,entry,stop,target=prices
    if not (stop<entry<target if side=="BUY" else target<entry<stop):
        return None
    return {"dedup_key":f'BTC:15m:{setup["configuration"]}:{setup["setup_id"]}:preentry',
        "content":f'BTC 15m | {setup["pattern"]} | {side} | Setup approaching confirmation\n'
        f'Current: {price:g} | Indicative entry: {entry:g} | SL: {stop:g} | TP: {target:g}\n'
        f'Waiting for: {setup["remaining_confirmation"]}\n'
        'Watchlist alert only; entry not confirmed. Paper strategy.'}
