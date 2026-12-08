"""BTC-only experimental price-action paper ledger adapter."""
import hashlib
import math
from btc_price_action import MODELS, detect_price_action

def append_price_action(window, asset, tf, mode, step, rows, active, seen, existing, biases=None):
    if asset!="BTC" or mode!="Forward paper": return 0
    stamp=int(window.timestamp.iloc[-1])+step
    count=0
    for config,(scenario,method) in MODELS.items():
        for side,direction in ((1,"Long"),(-1,"Short")):
            sid="BTC-"+config+("-BUY" if side==1 else "-SELL")
            if any(str(x.get("strategy","")).split(" ",1)[0]==sid for x in active): continue
            out=detect_price_action(window,side,config)
            if "Reference entry" not in out: continue
            e,s,t=(float(out[k]) for k in ("Reference entry","Stop","TP2"))
            if not all(math.isfinite(v) and v>0 for v in (e,s,t)) or side*(e-s)<=0 or side*(t-e)<=0: continue
            name=sid+" "+scenario+" "+method
            key=hashlib.sha256(f"{asset}:{tf}:{sid}:pa-v1:{stamp}:{mode}".encode()).hexdigest()
            identity=(name,direction,stamp)
            if key in seen or identity in existing: continue
            row=dict(setup_id=key,pair="BTCUSD",timeframe=tf,strategy=name,version="pa-v1",experiment="btc-price-action",side=direction,mode=mode,signal_close=stamp,reference_entry=e,stop=s,tp2_price=t,filled=False,tp1=False,tp2=False,tp3=False,sl=False,status="PENDING",htf_biases=biases or {})
            rows.append(row); active.append(row); seen.add(key); existing.add(identity); count+=1
    return count
