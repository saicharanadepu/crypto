"""Spot-only paper ledger; never submits orders."""
import math
FEE=.001
SLIP=.0005

def advance(item, frame, tf, signals, source, *, allow_entries=True):
    active=item.setdefault("active",[])
    completed=item.setdefault("completed",[])
    cursors=item.setdefault("cursors",{})
    last=int(frame.timestamp.iloc[-1])
    key=tf
    cursor=cursors.get(key)
    if cursor is not None and last<=cursor: return
    if cursor is not None and cursor < int(frame.timestamp.iloc[0]):
        raise ValueError("Paper ledger candle gap; reconciliation required")
    for p in list(active):
        if p["timeframe"]!=tf: continue
        if p["source"]!=source: raise ValueError("Paper ledger source changed; reconciliation required")
        for bar in frame.itertuples():
            if bar.timestamp<=max(p["signal_candle"],cursor or 0): continue
            if p["entry"] is None:
                entry=float(bar.open)*(1+SLIP)
                risk=entry-p["stop"]
                if risk<=0 or p["target"]-entry<2*risk:
                    active.remove(p); break
                p.update(entry=entry,qty=10.0/entry,position_notional=10.0,entry_candle=int(bar.timestamp))
            stop=bar.low<=p["stop"]
            target=bar.high>=p["target"]
            if stop or target:
                exitprice=(min(p["stop"],bar.open) if stop else p["target"])*(1-SLIP)
                pnl=p["qty"]*(exitprice-p["entry"]-FEE*(exitprice+p["entry"]))
                completed.append(dict(p,exit=exitprice,pnl=pnl,exit_candle=int(bar.timestamp),outcome="stop" if stop else "target"))
                active.remove(p); break
            p["unrealized_pnl"]=p["qty"]*(bar.close-p["entry"]-FEE*(bar.close+p["entry"]))
    for r in signals if allow_entries else ():
        if r["side"]!=1 or any(p["strategy"]==r["strategy"] and p["timeframe"]==tf for p in active): continue
        e,s,t=(r.get(k) for k in ("entry","stop","target"))
        if not all(isinstance(x,(int,float)) and math.isfinite(x) for x in (e,s,t)) or not 0<s<e<t: continue
        active.append(dict(strategy=r["strategy"],timeframe=tf,source=source,signal_candle=last,entry=None,stop=s,target=t))
    cursors[key]=last
