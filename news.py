import requests
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

FEEDS=[('CoinDesk','https://www.coindesk.com/arc/outboundfeeds/rss/'),('Cointelegraph','https://cointelegraph.com/rss'),('Decrypt','https://decrypt.co/feed'),('CryptoSlate','https://cryptoslate.com/feed/')]
FEEDS += [('Federal Reserve','https://www.federalreserve.gov/feeds/press_all.xml'),('BLS','https://www.bls.gov/feed/bls_latest.rss'),('BEA','https://www.bea.gov/rss/rss.xml'),('SEC','https://www.sec.gov/news/pressreleases.rss')]
def headlines():
    def fetch(feed):
        name,url=feed
        try:
            r=requests.get(url,timeout=(4,8),headers={'User-Agent':'CryptoWealthResearch/1.0'});r.raise_for_status()
            rows=[{'Source':name,'Headline':i.findtext('title',''),'Published':i.findtext('pubDate',''),'URL':i.findtext('link','')} for i in ET.fromstring(r.content).findall('.//item')[:80]]
            return rows, None if rows else name+': empty feed'
        except Exception as e: return [],f'{name}: {e}'
    rows=[];errors=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for items,error in pool.map(fetch,FEEDS):
            rows.extend(items)
            if error: errors.append(error)
    return list({x['URL']:x for x in rows if x['URL'] and x['Headline']}.values()),errors
