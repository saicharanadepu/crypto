"""Independent public-data workers. No orders or probability estimates."""
import json, time, urllib.request, concurrent.futures, pathlib, statistics, math
from datetime import datetime, timezone

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"CryptoResearch/5.1"}),timeout=15) as r:
        return json.load(r)

def technical():
    now=int(time.time())
    rows=get("https://www.bitstamp.net/api/v2/ohlc/btcusd/?step=300&limit=100")["data"]["ohlc"]
    rows=sorted({int(r["timestamp"]):r for r in rows if int(r["timestamp"])+300<=now}.values(),key=lambda r:int(r["timestamp"]))
    if len(rows)<31 or now-int(rows[-1]["timestamp"])-300>900: raise ValueError("Insufficient or stale candles")
    if any(int(b["timestamp"])-int(a["timestamp"])!=300 for a,b in zip(rows,rows[1:])): raise ValueError("Candle gap")
    p=float(rows[-1]["close"]); prior=rows[-31:-1]
    lo=min(float(r["low"]) for r in prior); hi=max(float(r["high"]) for r in prior)
    if not all(math.isfinite(v) and v>0 for v in (p,lo,hi)): raise ValueError("Invalid price")
    return {"close":p,"support":lo,"resistance":hi,"state":"breakout" if p>hi else "breakdown" if p<lo else "range","candle_end":int(rows[-1]["timestamp"])+300}

def dominance():
    d=get("https://api.coingecko.com/api/v3/global")["data"]
    return {"btc_d":d["market_cap_percentage"]["btc"],"usdt_d":d["market_cap_percentage"]["usdt"],"total_usd":d["total_market_cap"]["usd"],"source_time":d["updated_at"]}

def liquidity():
    d=get("https://stablecoins.llama.fi/stablecoincharts/all")
    r=d[-1]
    return {"stablecoin_supply_usd":float(r["totalCirculating"]["peggedUSD"]),"source_time":int(r["date"])}

def sentiment():
    rows=get("https://api.alternative.me/fng/?limit=0")["data"]
    rows=sorted(rows,key=lambda r:int(r["timestamp"]))
    latest=rows[-1]; episodes=[]; run=[]
    for r in rows:
        if r["value_classification"]=="Extreme Fear":
            if run and int(r["timestamp"])-int(run[-1]["timestamp"])!=86400: episodes.append(run);run=[]
            run.append(r)
        elif run: episodes.append(run);run=[]
    return {"score":int(latest["value"]),"classification":latest["value_classification"],"source_time":int(latest["timestamp"]),"current_fear_days":len(run),"completed_fear_episodes":len(episodes),"median_completed_days":statistics.median(map(len,episodes)) if episodes else None}

def derivatives():
    d=get("https://www.okx.com/api/v5/public/funding-rate?instId=BTC-USDT-SWAP")["data"][0]
    o=get("https://www.okx.com/api/v5/public/open-interest?instType=SWAP&instId=BTC-USDT-SWAP")["data"][0]
    return {"funding_rate":float(d["fundingRate"]),"open_interest_contracts":float(o["oi"]),"source_time":int(o["ts"])//1000}

WORKERS={"technical":(technical,900),"dominance":(dominance,1800),"liquidity":(liquidity,172800),"sentiment":(sentiment,172800),"derivatives":(derivatives,900)}
def collect():
    out={}
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        jobs={pool.submit(fn): (name,age) for name,(fn,age) in WORKERS.items()}
        for f in concurrent.futures.as_completed(jobs):
            name,age=jobs[f]
            try:
                d=f.result(); stamp=d.get("source_time",d.get("candle_end",0))
                if not -60<=time.time()-stamp<=age: raise ValueError("Stale or future source timestamp")
                out[name]={"status":"ok","data":d,"max_age":age}
            except Exception as e: out[name]={"status":"unavailable","error":str(e)[:200]}
    return out

def scenario(workers):
    t=workers.get("technical",{})
    if t.get("status")!="ok": return "Unavailable"
    return {"breakout":"Bullish breakout watch","breakdown":"Bearish breakdown watch","range":"Range / consolidation"}[t["data"]["state"]]

def main():
    path=pathlib.Path("data/btc_live.json");path.parent.mkdir(exist_ok=True)
    old=json.loads(path.read_text()) if path.exists() else {}
    w=collect(); state=scenario(w)
    stamp=datetime.now(timezone.utc).isoformat()
    alert=state!=old.get("scenario") and state not in ("Unavailable","Range / consolidation")
    result={"generated_at":stamp,"workers":w,"scenario":state,"new_alert":alert,"news":{"status":"not configured"}}
    tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(result,indent=2,allow_nan=False));tmp.replace(path)
if __name__=="__main__":main()
