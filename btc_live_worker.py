"""Independent public-data workers. No orders or probability estimates."""
import json, time, urllib.request, concurrent.futures, pathlib, statistics, math
from datetime import datetime, timezone

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"CryptoResearch/5.1"}),timeout=15) as r:
        return json.load(r)

def structure(rows, step, now):
    rows=sorted({int(r["timestamp"]):r for r in rows if int(r["timestamp"])+step<=now}.values(),key=lambda r:int(r["timestamp"]))
    if len(rows)<51 or not 0<=now-int(rows[-1]["timestamp"])-step<=step+900: raise ValueError("Insufficient or stale candles")
    if any(int(b["timestamp"])-int(a["timestamp"])!=step for a,b in zip(rows,rows[1:])): raise ValueError("Candle gap")
    for r in rows:
        o,h,l,c=(float(r[k]) for k in ("open","high","low","close"))
        if not all(math.isfinite(v) and v>0 for v in (o,h,l,c)) or not l<=min(o,c)<=max(o,c)<=h: raise ValueError("Invalid OHLC")
    p=float(rows[-1]["close"]); prior=rows[-21:-1]
    lo=min(float(r["low"]) for r in prior); hi=max(float(r["high"]) for r in prior)
    closes=[float(r["close"]) for r in rows]
    fast=statistics.mean(closes[-20:]); slow=statistics.mean(closes[-50:])
    return {"close":p,"support":lo,"resistance":hi,"trend":"bullish" if p>fast>slow else "bearish" if p<fast<slow else "mixed","state":"breakout" if p>hi else "breakdown" if p<lo else "range","candle_end":int(rows[-1]["timestamp"])+step}

def technical():
    now=int(time.time())
    frames={"1H":3600,"4H":14400,"Daily":86400}
    def load(item):
        name,step=item
        rows=get(f"https://www.bitstamp.net/api/v2/ohlc/btcusd/?step={step}&limit=100")["data"]["ohlc"]
        return name,structure(rows,step,now)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        f=dict(pool.map(load,frames.items()))
    ticker=get("https://www.bitstamp.net/api/v2/ticker/btcusd/")
    price=float(ticker["last"]); stamp=int(ticker["timestamp"])
    if not math.isfinite(price) or price<=0 or not -60<=now-stamp<=900: raise ValueError("Invalid or stale ticker")
    return {**f["4H"],"provider":"Bitstamp","live_price":price,"source_time":stamp,"frames":f,"model":"swing_v52"}

def dominance():
    errors=[]
    for source in ("CoinGecko","CoinPaprika"):
        try:
            if source=="CoinGecko":
                d=get("https://api.coingecko.com/api/v3/global")["data"]
                btc=float(d["market_cap_percentage"]["btc"])
                total=float(d["total_market_cap"]["usd"])
                usdt=float(d["market_cap_percentage"]["usdt"])
                stamp=int(d["updated_at"])
            else:
                d=get("https://api.coinpaprika.com/v1/global")
                btc=float(d["bitcoin_dominance_percentage"])
                total=float(d["market_cap_usd"])
                stamp=int(d["last_updated"])
                usdt=None
            if not all(math.isfinite(v) for v in (btc,total)) or not 0<btc<=100 or total<=0:
                raise ValueError("Invalid market capitalization")
            if usdt is not None and (not math.isfinite(usdt) or not 0<=usdt<=100):
                raise ValueError("Invalid USDT dominance")
            if not -60<=time.time()-stamp<=1800:
                raise ValueError("Source timestamp outside 30-minute freshness window")
            result={"btc_d":btc,"usdt_d":usdt,"total_usd":total,"source_time":stamp,"provider":source}
            if source=="CoinGecko":
                try:
                    coin=get("https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&ids=bitcoin")[0]
                    change=float(coin["price_change_percentage_24h"])
                    cap_change=float(coin["market_cap_change_percentage_24h"])
                    total_change=float(d["market_cap_change_percentage_24h_usd"])
                    from datetime import datetime
                    coin_stamp=datetime.fromisoformat(coin["last_updated"].replace("Z","+00:00")).timestamp()
                    if abs(coin_stamp-stamp)<=900 and all(math.isfinite(v) and v>-100 for v in (change,cap_change,total_change)):
                        previous=btc*(1+total_change/100)/(1+cap_change/100)
                        if 0<previous<=100:
                            result.update(price_change_24h=change,dominance_change_24h_pp=btc-previous)
                except Exception:
                    pass
            return result
        except Exception as exc:
            errors.append(f"{source}: {exc}")
    raise ValueError("; ".join(errors))

def liquidity():
    d=get("https://stablecoins.llama.fi/stablecoincharts/all")
    r=d[-1]
    return {"provider":"DefiLlama","stablecoin_supply_usd":float(r["totalCirculating"]["peggedUSD"]),"source_time":int(r["date"])}

def sentiment():
    rows=get("https://api.alternative.me/fng/?limit=0")["data"]
    rows=sorted(rows,key=lambda r:int(r["timestamp"]))
    latest=rows[-1]; episodes=[]; run=[]
    for r in rows:
        if r["value_classification"]=="Extreme Fear":
            if run and int(r["timestamp"])-int(run[-1]["timestamp"])!=86400: episodes.append(run);run=[]
            run.append(r)
        elif run: episodes.append(run);run=[]
    return {"provider":"Alternative.me","score":int(latest["value"]),"classification":latest["value_classification"],"source_time":int(latest["timestamp"]),"current_fear_days":len(run),"completed_fear_episodes":len(episodes),"median_completed_days":statistics.median(map(len,episodes)) if episodes else None}

def derivatives():
    d=get("https://www.okx.com/api/v5/public/funding-rate?instId=BTC-USDT-SWAP")["data"][0]
    o=get("https://www.okx.com/api/v5/public/open-interest?instType=SWAP&instId=BTC-USDT-SWAP")["data"][0]
    return {"provider":"OKX","funding_rate":float(d["fundingRate"]),"open_interest_contracts":float(o["oi"]),"source_time":int(o["ts"])//1000}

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
    f=t["data"].get("frames",{})
    if not all(k in f for k in ("Daily","4H","1H")): return "Unavailable"
    d,h,e=(f[k] for k in ("Daily","4H","1H"))
    if d["trend"]==h["trend"]=="bullish" and e["trend"]=="bullish": return "Bullish swing watch"
    if d["trend"]==h["trend"]=="bearish" and e["trend"]=="bearish": return "Bearish swing risk"
    return "Mixed / wait for alignment"

def main():
    path=pathlib.Path("data/btc_live.json");path.parent.mkdir(exist_ok=True)
    old=json.loads(path.read_text()) if path.exists() else {}
    w=collect(); state=scenario(w)
    stamp=datetime.now(timezone.utc).isoformat()
    alert=state!=old.get("scenario") and state not in ("Unavailable","Mixed / wait for alignment")
    result={"generated_at":stamp,"workers":w,"scenario":state,"new_alert":alert,"news":{"status":"not configured"}}
    tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(result,indent=2,allow_nan=False));tmp.replace(path)
if __name__=="__main__":main()
