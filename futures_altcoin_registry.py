"""Opt-in registry planning; does not activate workers or checkpoints."""
import re
from pathlib import Path

DEDICATED={"BTCUSDT","ETHUSDT","ZECUSDT","XAUUSDT","XAUTUSDT"}
FRAMES=("3M","5M","15M","30M","1H","4H","6H","12H","1D","1W")

def registered_assets(active_contracts, watchlist=None):
    if watchlist is None:
        watchlist=Path(__file__).with_name("pairs.txt").read_text().split()+["SOLUSDT"]
    active=set(active_contracts)
    return tuple(sorted(s[:-4] for s in set(watchlist)&active
                        if s not in DEDICATED and re.fullmatch(r"[A-Z0-9]{1,30}USDT",s)))

def batches(assets, batch_size=2):
    if not isinstance(batch_size,int) or not 1<=batch_size<=8:
        raise ValueError("Batch size must be 1 through 8")
    assets=tuple(sorted(set(assets)))
    return tuple(assets[i:i+batch_size] for i in range(0,len(assets),batch_size))

def scopes(batch):
    return tuple((asset,tf) for asset in batch for tf in FRAMES)
