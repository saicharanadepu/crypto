"""Free, explicitly configured sources. No guessed token identities or schedules."""
import json, math, re
from pathlib import Path
from datetime import datetime, timezone
import requests
ROOT=Path(__file__).resolve().parent
def now(): return datetime.now(timezone.utc).isoformat()
def positive(v):
    try:
        v=float(v)
        return v if math.isfinite(v) and v>0 else None
    except (ValueError,TypeError): return None
def validate(x, pairs):
    p=x['Pair']
    if p not in pairs or not x.get('Source URL','').startswith('https://'): raise ValueError('Invalid pair or source')
    t=datetime.fromisoformat(x['Unlock UTC'].replace('Z','+00:00'))
    if t.tzinfo is None or not positive(x['Tokens']): raise ValueError('Invalid date or amount')
    return {**x,'Unlock UTC':t.astimezone(timezone.utc).isoformat(),'Tokens':positive(x['Tokens'])}
def rpc(url, method, params):
    r=requests.post(url,json={'jsonrpc':'2.0','id':1,'method':method,'params':params},timeout=15)
    r.raise_for_status(); j=r.json()
    if 'error' in j: raise ValueError('RPC error')
    return j['result']
def contract_observation(c):
    # Explicit ABI selector for a documented read-only uint256 method.
    if not re.fullmatch(r'0x[0-9a-fA-F]{40}',c['address']) or not re.fullmatch(r'0x[0-9a-fA-F]{8}',c['selector']): raise ValueError('Invalid contract configuration')
    if int(rpc(c['rpc'],'eth_chainId',[]),16)!=int(c['chain_id']): raise ValueError('Wrong chain')
    block=rpc(c['rpc'],'eth_blockNumber',[])
    v=rpc(c['rpc'],'eth_call',[{'to':c['address'],'data':c['selector']},block])
    return {'Pair':c['Pair'],'Observation':c['meaning'],'Raw uint256':str(int(v,16)),'Block':int(block,16),'Source URL':c['Source URL'],'Observed UTC':now()}
def archive_public_schedule():
    path=ROOT/'data'/'unlock_history.json'
    old=json.loads(path.read_text()) if path.exists() else {'records':[]}
    records={(x['slug'],x['date']):x for x in old['records']}
    url='https://billibo6.github.io/unlockpulse/data.json'
    r=requests.get(url,timeout=30);r.raise_for_status()
    feed=r.json()
    if not isinstance(feed.get('events'),list): raise ValueError('Invalid public calendar')
    for e in feed['events']:
        if not all(e.get(k) for k in ('slug','sym','date')): continue
        try:
            t=datetime.fromisoformat(e['date'].replace('Z','+00:00'))
            if t.tzinfo is None: continue
        except (ValueError,TypeError): continue
        date=t.astimezone(timezone.utc).isoformat()
        key=(e['slug'],date)
        docs=(e.get('verify') or {}).get('docs') or {}
        prior=records.get(key,{})
        records[key]={**e,'date':date,'first_seen':prior.get('first_seen',now()),'last_seen':now(),'source_url':url,'verification_status':('Disputed or uncertain' if e.get('date_unconfirmed') or e.get('data_check') or docs.get('match') in ('date_differs','amount_differs') else 'Provider document match' if docs.get('match')=='match' else 'Provider reported'),'execution_status':'Unverified'}
    payload={'timestamp':now(),'records':list(records.values())}
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(payload,allow_nan=False,indent=2));tmp.replace(path)

def main():
    cfg=json.loads((ROOT/'unlock_sources.json').read_text())
    pairs=list(dict.fromkeys([p for p in (ROOT/'pairs.txt').read_text().upper().split() if re.fullmatch(r'[A-Z0-9]+USDT',p)]+['BTCUSDT','ETHUSDT','SOLUSDT','LINKUSDT','AAVEUSDT']))
    path=ROOT/'data'/'unlocks.json'; path.parent.mkdir(exist_ok=True)
    previous=json.loads(path.read_text()) if path.exists() else {}
    try: archive_public_schedule()
    except Exception as e: print('Public archive refresh failed:',type(e).__name__)
    events=[]; diagnostics=[]; observations=[]
    for x in cfg['official_events']:
        try: events.append(validate({**x,'Status':'Curated source; review required'},pairs))
        except Exception as e: diagnostics.append({'Source':'Official event','Status':str(e)})
    for f in cfg['official_feeds']:
        try:
            if not f.get('permission_note') or not f['url'].startswith('https://'): raise ValueError('Permission and HTTPS required')
            r=requests.get(f['url'],timeout=20);r.raise_for_status()
            rows=r.json()
            if not isinstance(rows,list): raise ValueError('Expected normalized JSON list')
            fresh=[validate({**x,'Source URL':f['url'],'Status':'Published feed; not independently verified','Retrieved UTC':now()},pairs) for x in rows]
            events.extend(fresh);diagnostics.append({'Source':f['url'],'Status':'Retrieved','Rows':len(fresh)})
        except Exception as e:
            diagnostics.append({'Source':f['url'],'Status':type(e).__name__})
            events.extend({**x,'Status':'Stale saved feed'} for x in previous.get('events',[]) if x.get('Source URL')==f['url'] and x.get('Pair') in pairs)
    for c in cfg['vesting_contracts']:
        try:
            if c['Pair'] not in pairs: continue
            observations.append(contract_observation(c))
        except Exception as e: diagnostics.append({'Source':c.get('Source URL','Contract'),'Status':type(e).__name__})
    ids=cfg['identity_map']; quotes={}
    try:
        r=requests.get('https://api.coingecko.com/api/v3/coins/markets',params={'vs_currency':'usd','ids':','.join(sorted(set(ids.values()))),'per_page':250},timeout=20);r.raise_for_status()
        quotes={x['id']:x for x in r.json()}
        diagnostics.append({'Source':'CoinGecko market API','Status':'Retrieved','Rows':len(quotes)})
    except Exception as e: diagnostics.append({'Source':'CoinGecko market API','Status':type(e).__name__})
    unique={}
    for x in events:
        q=quotes.get(ids.get(x['Pair']),{})
        supply=positive(q.get('circulating_supply'));price=positive(q.get('current_price'));volume=positive(q.get('total_volume'))
        impact=100*x['Tokens']/supply if supply else None
        x.update({'Circulating supply':supply,'Price USD':price,'Daily volume USD':volume,'Quote UTC':q.get('last_updated'),'Float impact %':impact,'Unlock USD':x['Tokens']*price if price else None,'Supply pressure':('Unknown' if impact is None else 'Low' if impact<1 else 'Moderate' if impact<3 else 'High' if impact<5 else 'Very high' if impact<10 else 'Critical')})
        unique[(x['Pair'],x['Unlock UTC'],x['Tokens'],x.get('Recipient',''))]=x
    payload={'timestamp':now(),'pairs':pairs,'events':list(unique.values()),'observations':observations,'diagnostics':diagnostics,'configured_feeds':len(cfg['official_feeds']),'configured_contracts':len(cfg['vesting_contracts'])}
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(payload,allow_nan=False,indent=2));tmp.replace(path)
if __name__=='__main__': main()
