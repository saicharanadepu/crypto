import json, time, subprocess, os
from pathlib import Path
from datetime import datetime, timezone
import requests
import pandas as pd
from btc_strategy_lab import analyze
from altcoin_paper import advance
from strategy_walkforward import replay
from altcoin_asset_intelligence import universe
from smc_monitor import FRAMES, load, save, scan
from altcoin_market_data import candles as shared_candles

ROOT=Path(__file__).resolve().parent
PATH=ROOT/"data"/"altcoin_intelligence.json"
def now(): return datetime.now(timezone.utc).isoformat()
def candles(symbol, interval, step):
    errors=[]
    for host in ("https://data-api.binance.vision","https://api.binance.com","https://api.binance.us"):
        try:
            r=requests.get(host+"/api/v3/klines",params={"symbol":symbol,"interval":interval,"limit":500},timeout=8)
            r.raise_for_status()
            d=pd.DataFrame([x[:6] for x in r.json()],columns=["timestamp","open","high","low","close","volume"]).astype(float)
            d.timestamp=d.timestamp/1000
            d=d[d.timestamp+step<=time.time()].reset_index(drop=True)
            if len(d)<100 or not d.timestamp.diff().dropna().eq(step).all() or time.time()-d.timestamp.iloc[-1]>2*step: raise ValueError("Incomplete or stale candles")
            return d,host
        except (requests.RequestException,ValueError,TypeError,KeyError,IndexError) as e:
            errors.append(type(e).__name__)
    raise ValueError("Exact spot candles unavailable: "+", ".join(errors))
def run():
    state=json.loads(PATH.read_text()) if PATH.exists() else {"assets":{}}
    state.setdefault("started_at", now())
    symbols=sorted(universe(),key=lambda s:(s!='AAVEUSDT',state['assets'].get(s,{}).get('updated_at','')))
    deadline=time.monotonic()+2400
    for symbol in symbols:
        if time.monotonic()>deadline: break
        item=state["assets"].setdefault(symbol,{})
        rows=[]; errors=[]
        for tf,step in (("15m",900),("30m",1800),("1h",3600),("4h",14400),("1d",86400)):
            try:
                d,source=candles(symbol,tf,step)
                current=[]
                for name,r in analyze(d).items():
                    current.append({"strategy":name,"timeframe":tf,"side":int(r["side"]),"reason":r["reason"],"entry":r.get("entry"),"stop":r.get("stop"),"target":r.get("target"),"source":source,"candle":int(d.timestamp.iloc[-1])})
                advance(item,d,tf,current,source)
                rows.extend(current)
                backtests=item.setdefault('backtests',[])
                if tf in ('1h','4h','1d') and not any(x['timeframe']==tf and x['source']==source for x in backtests) and len(d)>=350:
                    result=replay(d,warmup=250,long_only=True)
                    backtests[:]=[x for x in backtests if x['timeframe']!=tf]
                    backtests.extend(dict(x,timeframe=tf,source=source,holdout_start=result['holdout_start'],holdout_end=result['holdout_end']) for x in result['results'])
            except Exception as e:
                errors.append(tf+": "+type(e).__name__)
        if rows:
            path, ledger = load(symbol)
            contexts={}
            for tf,step in FRAMES.items():
                try: contexts[tf]=shared_candles(symbol,step)
                except Exception as e: errors.append(tf+": "+type(e).__name__)
            for tf,d in contexts.items():
                try: scan(d,symbol,tf,ledger,"Forward paper",contexts=contexts)
                except Exception as e:
                    errors.append(tf+" shared scan: "+repr(e))
                    print(symbol,errors[-1],flush=True)
            save(path,ledger)
        item.update(strategies=rows,updated_at=now(),error="; ".join(errors))
        state["updated_at"]=now()
        PATH.parent.mkdir(exist_ok=True)
        tmp=PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(state,allow_nan=False,default=float))
        tmp.replace(PATH)
        print(symbol,"published locally",len(rows),flush=True)
        if os.environ.get("GITHUB_ACTIONS")=="true":
            subprocess.run(["git","add",str(PATH),"data/altcoin_smc_scan_cursors.json"] if Path("data/altcoin_smc_scan_cursors.json").exists() else ["git","add",str(PATH)],check=True)
            if rows: subprocess.run(["git","add",str(path)],check=True)
            if subprocess.run(["git","diff","--cached","--quiet"]).returncode==1:
                subprocess.run(["git","commit","-m","Checkpoint altcoin research "+symbol],check=True)
                subprocess.run(["git","pull","--rebase"],check=True)
                subprocess.run(["git","push"],check=True)
if __name__=="__main__": run()
