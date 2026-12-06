"""Deterministic offline execution replay; no live feed or persistent ledger."""
import pandas as pd

def replay(bars, signals, step, fee=.001, slippage=.0005, expiry=80):
    d=bars.sort_values("timestamp").drop_duplicates("timestamp")
    by_time={int(b.timestamp):b for b in d.itertuples()}
    results=[]; busy={}
    for s in sorted(signals,key=lambda x:x["signal_close"]):
        if not s["accepted"]: continue
        key=(s["model"],s["variant"])
        t=int(s["signal_close"])
        if t<busy.get(key,0): continue
        side=1 if s["side"]=="Long" else -1
        stop=s["stop"]; target=s["targets"][1]["price"]
        row=dict(s); row.update(status="UNFILLED",net_r=None)
        first=by_time.get(t)
        if first is None:
            results.append(row); continue
        entry=float(first.open)*(1+side*slippage)
        stop_fill=stop*(1-side*slippage)
        risk=side*(entry-stop_fill)+fee*(entry+stop_fill)
        reward=side*(target*(1-side*slippage)-entry)-fee*(entry+target*(1-side*slippage))
        if side*(entry-stop)<=0 or risk<=0 or reward/risk<2:
            row["status"]="REJECTED_AT_FILL"; results.append(row); continue
        row.update(status="OPEN",fill=entry,risk=risk)
        for i in range(expiry):
            b=by_time.get(t+i*step)
            if b is None:
                row["status"]="INCOMPLETE"; break
            hit_stop=side*((b.low if side==1 else b.high)-stop)<=0
            hit_target=side*((b.high if side==1 else b.low)-target)>=0
            if hit_stop or hit_target or i==expiry-1:
                raw=(min(stop,b.open) if side==1 else max(stop,b.open)) if hit_stop else target if hit_target else b.close
                x=raw*(1-side*slippage)
                row.update(status="SL" if hit_stop else "TP2" if hit_target else "EXPIRED",
                           exit=x,net_r=(side*(x-entry)-fee*(entry+x))/risk,
                           resolved_at=t+(i+1)*step,same_bar_conflict=hit_stop and hit_target)
                break
        busy[key]=row.get("resolved_at",float("inf"))
        results.append(row)
    return results

def performance(rows):
    d=pd.DataFrame(rows)
    if d.empty: return pd.DataFrame()
    output=[]
    for (model,variant),g in d.groupby(["model","variant"]):
        r=g.net_r.dropna()
        output.append(dict(model=model,variant=variant,signals=len(g),closed=len(r),
                           open=int((g.status=="OPEN").sum()),incomplete=int((g.status=="INCOMPLETE").sum()),
                           win_rate=float((r>0).mean()) if len(r) else None,
                           total_net_r=float(r.sum()) if len(r) else None))
    return pd.DataFrame(output)
