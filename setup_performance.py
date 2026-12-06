"""Research-only setup outcome evaluation. Candles must be closed and ordered."""
import math
from collections import defaultdict

TIMEFRAMES=("5M","15M","30M","1H","4H")

def evaluate(setup, candles, as_of):
    side=setup["side"]
    entry,stop,*targets=[float(setup[k]) for k in ("entry","stop","tp1","tp2","tp3")]
    if side not in (1,-1) or setup["timeframe"] not in TIMEFRAMES or not all(math.isfinite(x) and x>0 for x in [entry,stop,*targets]) or not side*(entry-stop)>0 or not 0<side*(targets[0]-entry)<side*(targets[1]-entry)<side*(targets[2]-entry):
        raise ValueError("Invalid setup")
    filled=False; hits=[False]*3; stopped=False; ambiguous=False
    last=setup["signal_close"]
    for c in candles:
        t=c["close_time"]
        if t<=setup["signal_close"]: continue
        if t>as_of or t>setup["expires_at"]: break
        if t<=last: raise ValueError("Unordered candles")
        last=t
        lo,hi=float(c["low"]),float(c["high"])
        if not math.isfinite(lo) or not math.isfinite(hi) or lo>hi: raise ValueError("Invalid candle")
        new=not filled
        if new:
            if not lo<=entry<=hi: continue
            filled=True
        stop_hit=lo<=stop if side==1 else hi>=stop
        reached=[hi>=x if side==1 else lo<=x for x in targets]
        if stop_hit:
            ambiguous=any(r and not h for r,h in zip(reached,hits))
            stopped=True;break
        if new:
            # Target may have occurred before the entry within this candle.
            ambiguous=ambiguous or any(reached)
            continue
        hits=[a or b for a,b in zip(hits,reached)]
        if hits[-1]: break
    status="SL" if stopped else "TP3" if hits[-1] else "EXPIRED" if as_of>=setup["expires_at"] else "OPEN" if filled else "PENDING"
    return {"setup_id":setup["id"],"pair":setup["pair"],"strategy":setup["strategy"],"timeframe":setup["timeframe"],"side":side,"filled":filled,"tp1":hits[0],"tp2":hits[1],"tp3":hits[2],"sl":stopped,"status":status,"ambiguous":ambiguous}

def wilson_lower(wins,n,z=1.96):
    if not n:return None
    p=wins/n
    return (p+z*z/(2*n)-z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)))/(1+z*z/n)

def report(outcomes):
    groups=defaultdict(list); seen=set()
    for r in outcomes:
        if r["setup_id"] in seen: raise ValueError("Duplicate setup ID")
        seen.add(r["setup_id"])
        groups[(r["pair"],r["strategy"],r["timeframe"],r["side"])].append(r)
    rows=[]
    for (pair,strategy,tf,side),g in groups.items():
        resolved=[r for r in g if r["filled"] and r["status"] in ("SL","TP3","EXPIRED")]
        n=len(resolved); wins=sum(r["tp2"] for r in resolved)
        rows.append(dict(pair=pair,strategy=strategy,timeframe=tf,side=side,signals=len(g),fills=sum(r["filled"] for r in g),resolved=n,ambiguous=sum(r["ambiguous"] for r in g),**{k+"_rate":sum(r[k] for r in resolved)/n if n else None for k in ("tp1","tp2","tp3","sl")},tp2_lower_95=wilson_lower(wins,n),confidence_status="Insufficient sample" if n<30 else "Historical estimate; validation required"))
    return rows
