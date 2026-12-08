"""Opt-in adapter for existing paper ledger. No exchange orders."""
import hashlib
from .btc_price_action_backtest import ALL_CONFIGS, collect_signals

def append_confirmed(window, asset, tf, mode, step, rows, active, seen, existing,
                     enabled=(), biases=None):
    if asset!="BTC" or mode!="Forward paper" or not enabled: return 0
    stamp=int(window.timestamp.iloc[-1])+step
    count=0
    for config in enabled:
        if config not in ALL_CONFIGS: raise ValueError("Unknown BTC Notes configuration")
        if any(str(x.get("strategy","")).split(" ",1)[0]==config for x in active): continue
        signals=collect_signals(window,config,.25,3.,2.)
        latest=signals[signals["index"]==len(window)-1]
        if len(latest)!=1: continue
        s=latest.iloc[0]
        direction="Long" if s.side=="BUY" else "Short"
        name=config+" BTC Notes"
        key=hashlib.sha256(f"{asset}:{tf}:{config}:notes-v1:{direction}:{stamp}:{mode}".encode()).hexdigest()
        identity=(name,direction,stamp)
        if key in seen or identity in existing: continue
        row=dict(setup_id=key,pair=asset+"USD",timeframe=tf,strategy=name,
                 version="notes-v1",experiment="btc-notes",side=direction,mode=mode,
                 signal_close=stamp,reference_entry=float(s.reference),stop=float(s.stop),
                 tp2_price=float(s.target),filled=False,tp1=False,tp2=False,tp3=False,
                 sl=False,status="PENDING",htf_biases=biases or {})
        rows.append(row); active.append(row); seen.add(key); existing.add(identity); count+=1
    return count
