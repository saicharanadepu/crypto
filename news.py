import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
def headlines():
    rows=[]; errors=[]
    for name,url in [('CoinDesk','https://www.coindesk.com/arc/outboundfeeds/rss/'),('Cointelegraph','https://cointelegraph.com/rss')]:
        try:
            r=requests.get(url,timeout=12);r.raise_for_status()
            for item in ET.fromstring(r.content).findall('.//item')[:30]:
                rows.append({'Source':name,'Headline':item.findtext('title',''),'Published':item.findtext('pubDate',''),'URL':item.findtext('link','')})
        except Exception as e: errors.append(f'{name}: {e}')
    return rows,errors
