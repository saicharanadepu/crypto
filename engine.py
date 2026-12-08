import time
import requests
import threading
_http=threading.local()
import pandas as pd
BASES={'Binance USDT-M Futures':'https://fapi.binance.com'}
def get(base,path,**params):
    if base not in BASES.values() or not path.startswith('/fapi/v1/'):
        raise ValueError('Only configured USDT-M futures endpoints are allowed')
    if not hasattr(_http,'session'): _http.session=requests.Session()
    r=_http.session.get(base+path,params=params,timeout=(4,10))
    r.raise_for_status()
    return r.json()
def markets(base):
    return {x['symbol'] for x in get(base,'/fapi/v1/exchangeInfo')['symbols'] if x['status']=='TRADING' and x.get('contractType')=='PERPETUAL' and x['quoteAsset']=='USDT' and x.get('marginAsset')=='USDT'}
def candles(base,pair,interval):
    raw=get(base,'/fapi/v1/klines',symbol=pair,interval=interval,limit=100)
    d=pd.DataFrame([x[:7] for x in raw],columns=['time','open','high','low','close','volume','end']).astype(float)
    d=d[d.end<time.time()*1000].reset_index(drop=True)
    step={'1d':86400000,'4h':14400000}[interval]
    if len(d)<60 or not d.time.diff().dropna().eq(step).all() or time.time()*1000-d.end.iloc[-1]>step*1.1 or (d.low<=0).any() or (d.volume<0).any(): raise ValueError('Missing, stale or invalid candles')
    return d
def trend_direction(d):
    # Confirmed five-candle pivots, using closed candles only.
    highs=[]; lows=[]
    for i in range(2,len(d)-2):
        hi=d.high.iloc[i-2:i+3]; lo=d.low.iloc[i-2:i+3]
        if d.high.iloc[i]==hi.max() and (hi==hi.max()).sum()==1: highs.append(d.high.iloc[i])
        if d.low.iloc[i]==lo.min() and (lo==lo.min()).sum()==1: lows.append(d.low.iloc[i])
    if len(highs)<2 or len(lows)<2: return 'Unconfirmed'
    if highs[-1]>highs[-2] and lows[-1]>lows[-2]: return 'Bullish'
    if highs[-1]<highs[-2] and lows[-1]<lows[-2]: return 'Bearish'
    return 'Mixed / transition'
def analyze(d,h):
    c=d.iloc[-1]; prior=d.iloc[-21:-1]; last=h.iloc[-1]
    level=h.high.iloc[-25:-5].max(); bos=(h.close.iloc[-5:-1]>level).any(); retest=bos and last.low<=level*1.01 and last.close>level
    mean=h.volume.iloc[-21:-1].mean(); rv=last.volume/mean if mean>0 else 0
    sweep=c.low<prior.low.min() and c.close>prior.low.min(); breakout=c.close>prior.high.max(); trend=c.close>prior.close.mean()
    score=20*sum(map(bool,[trend,sweep or breakout,bos,retest,rv>=1.5]))
    signal='EXIT REVIEW' if c.close<prior.low.min() else 'RALLY WATCH' if score==100 else 'REVERSAL WATCH' if sweep else 'WAIT'
    return {'Trend Direction':trend_direction(d),'Signal':signal,'Score':score,'Daily close':c.close,'4H RVOL':round(rv,2),'Retest reference':level,'Evidence':', '.join(k for k,v in [('daily sweep',sweep),('daily breakout',breakout),('4H breakout',bos),('4H retest',retest),('volume',rv>=1.5)] if v) or 'No qualifying event'}
