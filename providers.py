import time
import threading
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict
_cache_lock=threading.Lock()
_candles=OrderedDict()
_catalogs={}

def cached_catalog(name):
    with _cache_lock: hit=_catalogs.get(name)
    if hit and time.monotonic()-hit[0]<1800: return hit[1]
    result=catalog(name)
    with _cache_lock: _catalogs[name]=(time.monotonic(),result)
    return result

def cached_history(name,symbol,tf):
    step={'1d':86400000,'4h':14400000}[tf]
    key=(name,symbol,tf)
    expected=int(time.time()*1000)//step*step-1
    with _cache_lock:
        hit=_candles.get(key)
        if hit is not None and int(hit.end.iloc[-1])==expected:
            _candles.move_to_end(key)
            return hit.copy()
    result=history(name,symbol,tf)
    with _cache_lock:
        _candles[key]=result.copy(); _candles.move_to_end(key)
        while len(_candles)>4000: _candles.popitem(last=False)
    return result
import pandas as pd
from engine import get,markets,candles,BASES

AUTO='Auto Multi-Exchange'
PROVIDERS=[*BASES,'KuCoin public spot','Gate public spot']
def catalog(name):
    if name in BASES: return {p:p for p in markets(BASES[name])}
    if name=='KuCoin public spot':
        data=get('https://api.kucoin.com','/api/v2/symbols')['data']
        return {x['baseCurrency']+'USDT':x['symbol'] for x in data if x['quoteCurrency']=='USDT' and x['enableTrading']}
    data=get('https://api.gateio.ws','/api/v4/spot/currency_pairs')
    return {x['base']+'USDT':x['id'] for x in data if x['quote']=='USDT' and x['trade_status']=='tradable'}

def history(name,symbol,tf):
    if name in BASES: return candles(BASES[name],symbol,tf)
    step={'1d':86400,'4h':14400}[tf]; now=int(time.time())
    if name=='KuCoin public spot':
        raw=get('https://api.kucoin.com','/api/v1/market/candles',symbol=symbol,type={'1d':'1day','4h':'4hour'}[tf],startAt=now-step*101,endAt=now)['data']
        rows=[[float(x[0])*1000,x[1],x[3],x[4],x[2],x[5]] for x in raw]
    else:
        raw=get('https://api.gateio.ws','/api/v4/spot/candlesticks',currency_pair=symbol,interval=tf,limit=101)
        rows=[[float(x[0])*1000,x[5],x[3],x[4],x[2],x[6]] for x in raw]
    d=pd.DataFrame(rows,columns=['time','open','high','low','close','volume']).astype(float)
    d['end']=d.time+step*1000-1
    d=d[d.end<now*1000].sort_values('time').drop_duplicates('time').tail(100).reset_index(drop=True)
    if len(d)<60 or not d.time.diff().dropna().eq(step*1000).all() or now*1000-d.end.iloc[-1]>step*1100 or not d.apply(lambda x:x.map(lambda v:float('-inf')<v<float('inf'))).all().all() or (d.low<=0).any() or (d.volume<0).any() or (d.high<d[['open','close','low']].max(axis=1)).any() or (d.low>d[['open','close']].min(axis=1)).any(): raise ValueError('Missing, stale or invalid candles')
    return d

class Router:
    def __init__(self,mode):
        self.catalogs={}; self.errors={}; self.blocked=set(); self.lock=threading.Lock(); self.gates={name:threading.Lock() for name in PROVIDERS}; self.next_request={}
        names=PROVIDERS if mode==AUTO else [mode]
        with ThreadPoolExecutor(max_workers=4) as pool:
            jobs={name:pool.submit(cached_catalog,name) for name in names}
            for name in names:
                try: self.catalogs[name]=jobs[name].result()
                except Exception as e: self.errors[name]=str(e)
    def paced_history(self,name,symbol,tf):
        step={'1d':86400000,'4h':14400000}[tf]
        with _cache_lock:
            hit=_candles.get((name,symbol,tf))
            if hit is not None and int(hit.end.iloc[-1])==int(time.time()*1000)//step*step-1:
                _candles.move_to_end((name,symbol,tf))
                return hit.copy()
        delay=self.next_request.get(name,0)-time.monotonic()
        if delay>0: time.sleep(delay)
        try: return cached_history(name,symbol,tf)
        finally: self.next_request[name]=time.monotonic()+.35
    def load(self,pair):
        failures=[]
        for name,items in self.catalogs.items():
            if pair not in items: continue
            with self.lock: blocked=name in self.blocked
            if blocked:
                failures.append(name+': provider unavailable for this scan'); continue
            try:
                with self.gates[name]:
                    with self.lock:
                        if name in self.blocked: continue
                    try:
                        d=self.paced_history(name,items[pair],'1d')
                        h=self.paced_history(name,items[pair],'4h')
                    except Exception as e:
                        if getattr(getattr(e,'response',None),'status_code',None) in (429,418,403,451):
                            with self.lock: self.blocked.add(name)
                        raise
                return d,h,name,items[pair],'; '.join(failures)
            except Exception as e:
                failures.append(name+': '+str(e))
                if getattr(getattr(e,'response',None),'status_code',None) in (429,418,403,451):
                    with self.lock: self.blocked.add(name)
        reason='History/API failure' if failures else 'Listing unverified' if self.errors else 'Not listed on selected providers'
        raise ValueError(reason+'; '+'; '.join(failures+[k+': '+v for k,v in self.errors.items()]))
