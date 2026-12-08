import threading
import time
from collections import OrderedDict
_analysis_cache=OrderedDict()
_analysis_lock=threading.Lock()
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd
from providers import Router
from engine import analyze
from zones import zones
from intelligence import intelligence
from timeframes import multi
from opportunities import extra
from integrated_opportunities import smc

def scan(mode, pairs, progress, partial=None):
    started=time.monotonic()
    last_publish=started
    router=Router(mode); rows={}
    def one(p):
        row={'Pair':p,'Signal':'NO DATA','Data source':None,'Data status':'Unavailable','Evidence':'Awaiting data'}
        try:
            daily,four,source,symbol,notes=router.load(p)
            key=(source,symbol,int(daily.end.iloc[-1]),int(four.end.iloc[-1]),int(pd.util.hash_pandas_object(daily,index=False).sum()),int(pd.util.hash_pandas_object(four,index=False).sum()))
            with _analysis_lock:
                cached=_analysis_cache.get(key)
                if cached is not None: _analysis_cache.move_to_end(key)
            if cached is not None:
                result=cached.copy()
            else:
                result=analyze(daily,four)
                module_errors=[]
                for module in (zones,intelligence,multi,extra,smc):
                    try: result.update(module(daily,four))
                    except Exception as exc: module_errors.append(f'{module.__name__}: {exc}')
                if module_errors: result['Module warnings']='; '.join(module_errors)
                else:
                    with _analysis_lock:
                        _analysis_cache[key]=result.copy()
                        while len(_analysis_cache)>400: _analysis_cache.popitem(last=False)
            row['Analysis cache']='Reused' if cached is not None else 'Computed'
            row['Daily candle end UTC']=pd.to_datetime(daily.end.iloc[-1],unit='ms',utc=True).isoformat()
            row['4H candle end UTC']=pd.to_datetime(four.end.iloc[-1],unit='ms',utc=True).isoformat()
            row.update(result)
            row.update({'Data source':source,'Source pair':symbol,'Data status':'Candles validated; identity by ticker','Provider notes':notes})
        except Exception as e:
            row['Evidence']=str(e); row['Data status']=str(e).split(';')[0]
        return row
    priority=['BTCUSDT','ETHUSDT','MOVEUSDT','PIPPINUSDT','CHIPUSDT','SOLUSDT','BULLAUSDT']
    ordered=sorted(pairs,key=lambda p:priority.index(p) if p in priority else len(priority))
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending={pool.submit(one,p):p for p in ordered}
        for i,future in enumerate(as_completed(pending),1):
            p=pending[future]; rows[p]=future.result(); progress(i,len(pairs),p)
            if partial and (i==1 or time.monotonic()-last_publish>=15):
                partial(pd.DataFrame(list(rows.values())),i,len(pairs),time.monotonic()-started)
                last_publish=time.monotonic()
    return pd.DataFrame([rows[p] for p in pairs]),pd.Timestamp.now(tz='UTC').isoformat()

class ScanWorker:
    def __init__(self):
        self.lock=threading.Lock()
        self.pool=ThreadPoolExecutor(max_workers=1)
        self.future=None
        self.progress=(0,0,'')
        self.result=None
        self.error=None
        self.partial=None
        self.started=None
    def start(self,mode,pairs):
        with self.lock:
            if self.future and not self.future.done(): return False
            self.progress=(0,len(pairs),'Starting')
            self.partial=None
            self.started=time.monotonic()
            self.error=None
            self.future=self.pool.submit(self.run,mode,tuple(pairs))
            return True
    def run(self,mode,pairs):
        def update(i,n,p):
            with self.lock: self.progress=(i,n,p)
        def publish(frame,i,n,elapsed):
            with self.lock: self.partial=(frame,i,n,elapsed)
        try:
            frame,stamp=scan(mode,pairs,update,publish)
            with self.lock:
                if frame.Signal.ne('NO DATA').any() or self.result is None: self.result=(frame,stamp,mode)
                if not frame.Signal.ne('NO DATA').any(): self.error='No valid market candles returned. Check provider availability.'
        except Exception as e:
            with self.lock: self.error=str(e)
        finally:
            with self.lock: self.partial=None
    def preview(self):
        with self.lock: return self.partial
    def state(self):
        with self.lock: return (bool(self.future and not self.future.done()),self.progress,self.result,self.error)
