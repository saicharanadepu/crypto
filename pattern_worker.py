import json,time
from pattern_workspace import ROOT,FRAMES
from altcoin_asset_intelligence import universe
from altcoin_market_data import candles
from historical_pattern import detect_pattern, detect_swing, swing_points

def run():
    from strategy_configuration import load as load_config, allowed
    config=load_config()
    ROOT.mkdir(parents=True,exist_ok=True)
    for symbol in universe():
        path=ROOT/(symbol+".json")
        state=json.loads(path.read_text()) if path.exists() else {"trades":[],"cursors":{}}
        for tf,step in FRAMES.items():
            try: d=candles(symbol,step)
            except Exception as e:
                print(symbol,tf,str(e),flush=True); continue
            stamp=int(d.timestamp.iloc[-1])
            cursor=state["cursors"].get(tf,stamp-step)
            for i in range(len(d)):
                t=int(d.timestamp.iloc[i])
                if t<=cursor: continue
                bar=d.iloc[i]
                for r in state["trades"]:
                    if r["tf"]!=tf or r["status"]!="OPEN" or t<=r["filled_at"]: continue
                    side=r["side"]
                    stop=bar.low<=r["stop"] if side==1 else bar.high>=r["stop"]
                    target=bar.high>=r["target"] if side==1 else bar.low<=r["target"]
                    if stop or target:
                        x=r["stop"] if stop else r["target"]
                        r.update(status="SL" if stop else "TP",exit=x,closed_at=t,net=side*(x-r["entry"])*r["qty"]-.001*(x+r["entry"])*r["qty"])
                if t!=stamp: continue
                for model,fn,name in [("PAT01",detect_pattern,"Historical analog breakout"),("PAT02",detect_swing,"Historical swing breakout")]:
                    for side in (1,-1):
                        if any(r["tf"]==tf and r["side"]==side and r.get("model","PAT01")==model and r["status"]=="OPEN" for r in state["trades"]): continue
                        if not allowed(symbol,model,tf,side,config): continue
                        sig=fn(d,side,name)
                        if sig["Stage"]!="RETEST": continue
                        e=sig["Reference entry"]
                        state["trades"].append(dict(model=model,symbol=symbol,tf=tf,side=side,status="OPEN",entry=e,stop=sig["Stop"],target=sig["TP2"],qty=10/e,filled_at=t,net=None))
            state["cursors"][tf]=stamp
        tmp=path.with_suffix(".tmp"); tmp.write_text(json.dumps(state,allow_nan=False)); tmp.replace(path)
        print(symbol,len(state["trades"]),flush=True)
if __name__=="__main__": run()
