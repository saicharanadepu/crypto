"""CoinDCX futures discovery; spot research mapping is provisional."""
import requests
import re
from pathlib import Path
import json
URL='https://api.coindcx.com/exchange/v1/derivatives/futures/data/active_instruments'
def discover():
    contracts=[]; errors=[]
    for margin in ('USDT','INR'):
        try:
            r=requests.get(URL,params={'margin_currency_short_name[]':margin},timeout=15)
            r.raise_for_status()
            data=r.json()
            if not isinstance(data,list) or not data: raise ValueError('Empty or unexpected instrument response')
            for item in data:
                raw=item if isinstance(item,str) else item.get('pair') if isinstance(item,dict) else None
                if not isinstance(raw,str): raise ValueError('Unexpected instrument record')
                contracts.append({'Contract':raw,'Margin':margin})
        except Exception as e: errors.append(margin+': '+str(e))
    return contracts,errors
def universe(base,contracts):
    pairs=list(base)
    for row in contracts:
        m=re.fullmatch(r'B-([A-Z0-9]+)_USDT',row['Contract'].upper())
        if m: pairs.append(m.group(1)+'USDT')
    return list(dict.fromkeys(pairs))
def load():
    path=Path(__file__).with_name('data')/'coindcx_instruments.json'
    rows,errors=discover()
    if errors and path.exists():
        try:
            old=json.loads(path.read_text())
            rows=list({(r['Contract'],r['Margin']):r for r in old+rows}.values())
            errors.append('Saved instruments included; listings may be stale.')
        except Exception: pass
    return rows,errors
