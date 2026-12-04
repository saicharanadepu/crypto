import time
import requests
import threading
_http=threading.local()
import pandas as pd
BASES={'Binance.US':'https://api.binance.us','Binance public data (where permitted)':'https://data-api.binance.vision'}
def get(base,path,**params):
    if not hasattr(_http,'session'): _http.session=requests.Session()
    r=_http.session.get(base+path,params=params,timeout=(4,10))
    r.raise_for_status()
    return r.json()
def markets(base):
    return {x['symbol'] for x in get(base,'/api/v3/exchangeInfo')['symbols'] if x['status']=='TRADING' and x.get('isSpotTradingAllowed') and x['quoteAsset']=='USDT'}
def candles(base,pair,interval):
    raw=get(base,'/api/v3/klines',symbol=pair,interval=interval,limit=100)
    d=pd.DataFrame([x[:7] for x in raw],columns=['time','open','high','low','close','volume','end']).astype(float)
    d=d[d.end<time.time()*1000].reset_index(drop=True)
    step={'1d':86400000,'4h':14400000}[interval]
    if len(d)<60 or not d.time.diff().dropna().eq(step).all() or time.time()*1000-d.end.iloc[-1]>step*1.1 or (d.low<=0).any() or (d.volume<0).any(): raise ValueError('Missing, stale or invalid candles')
    return d
def analyze(d,h):
    c=d.iloc[-1]; prior=d.iloc[-21:-1]; last=h.iloc[-1]
    level=h.high.iloc[-25:-5].max(); bos=(h.close.iloc[-5:-1]>level).any(); retest=bos and last.low<=level*1.01 and last.close>level
    mean=h.volume.iloc[-21:-1].mean(); rv=last.volume/mean if mean>0 else 0
    sweep=c.low<prior.low.min() and c.close>prior.low.min(); breakout=c.close>prior.high.max(); trend=c.close>prior.close.mean()
    score=20*sum(map(bool,[trend,sweep or breakout,bos,retest,rv>=1.5]))
    signal='EXIT REVIEW' if c.close<prior.low.min() else 'RALLY WATCH' if score==100 else 'REVERSAL WATCH' if sweep else 'WAIT'
    return {'Signal':signal,'Score':score,'Daily close':c.close,'4H RVOL':round(rv,2),'Retest reference':level,'Evidence':', '.join(k for k,v in [('daily sweep',sweep),('daily breakout',breakout),('4H breakout',bos),('4H retest',retest),('volume',rv>=1.5)] if v) or 'No qualifying event'}
