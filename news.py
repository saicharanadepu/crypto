import requests
import re, time, threading
from urllib.parse import urlsplit
_cache = {}
_lock = threading.Lock()
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

FEEDS=[('CoinDesk','https://www.coindesk.com/arc/outboundfeeds/rss/'),('Cointelegraph','https://cointelegraph.com/rss'),('Decrypt','https://decrypt.co/feed'),('CryptoSlate','https://cryptoslate.com/feed/')]
FEEDS += [('Federal Reserve','https://www.federalreserve.gov/feeds/press_all.xml'),('FRED','https://fredblog.stlouisfed.org/feed/'),('BEA','https://www.bea.gov/rss/rss.xml'),('SEC','https://www.sec.gov/news/pressreleases.rss')]
def headlines():
    def fetch(feed):
        name,url=feed
        with _lock:
            cached = _cache.get(name)
        if cached and time.time()-cached[0]<300:
            return cached[1], None
        try:
            r=requests.get(url,timeout=(4,8),headers={'User-Agent':'CryptoWealthResearch/1.0'});r.raise_for_status()
            rows=[{'Source':name,'Headline':i.findtext('title',''),'Published':i.findtext('pubDate',''),'URL':i.findtext('link','')} for i in ET.fromstring(r.content).findall('.//item')[:80]]
            if not rows: raise ValueError('empty feed')
            with _lock: _cache[name]=(time.time(),rows)
            return rows, None
        except Exception:
            if cached and time.time()-cached[0]<86400:
                return cached[1], f'{name}: cached feed ({int((time.time()-cached[0])/60)} min old)'
            return [], f'{name}: temporarily unavailable'
    rows=[];errors=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for items,error in pool.map(fetch,FEEDS):
            rows.extend(items)
            if error: errors.append(error)
    unique={}
    for x in rows:
        if urlsplit(x['URL']).scheme!='https' or not x['Headline']: continue
        key=re.sub(r'[^a-z0-9]+',' ',x['Headline'].lower()).strip()
        unique.setdefault(key,x)
    return list(unique.values()),errors
