import json
import os
import re
from pathlib import Path
from datetime import datetime,timezone
import pandas as pd
from providers import Router,AUTO
from engine import analyze
from zones import zones
from intelligence import intelligence
from timeframes import multi
from opportunities import extra
from integrated_opportunities import smc

def main():
    root=Path(__file__).resolve().parent
    pairs=list(dict.fromkeys([p for p in (root/'pairs.txt').read_text().upper().split() if re.fullmatch(r'[A-Z0-9]+USDT',p)]+['BTCUSDT','ETHUSDT','SOLUSDT','LINKUSDT','AAVEUSDT']))
    from coindcx_universe import load, universe
    contracts,errors=load()
    pairs=universe(pairs,contracts)
    for error in errors: print('CoinDCX catalog:',error,flush=True)

    router=Router(AUTO)
    rows=[]
    for pair in pairs:
        row={'Pair':pair,'Signal':'NO DATA','Data source':None,'Data status':'Unavailable'}
        try:
            d,h,source,symbol,notes=router.load(pair)
            row.update(analyze(d,h))
            warnings=[]
            for module in (zones,intelligence,multi,extra,smc):
                try: row.update(module(d,h))
                except Exception as exc: warnings.append(f'{module.__name__}: {exc}')
            if warnings: row['Module warnings']='; '.join(warnings)
            row.update({'Data source':source,'Source pair':symbol,'Data status':'Candles validated; identity by ticker','Provider notes':notes})
        except Exception as e:
            row['Evidence']=str(e);row['Data status']=str(e).split(';')[0]
        rows.append(row)
        print(pair,row['Signal'],flush=True)
    count=sum(r['Signal']!='NO DATA' for r in rows)
    if not count: raise RuntimeError('No valid market data; preserve previous successful snapshot')
    stamp=datetime.now(timezone.utc).isoformat()
    payload={'timestamp':stamp,'tracked':len(pairs),'analyzed':count,'rows':json.loads(pd.DataFrame(rows).to_json(orient='records'))}
    dest=root/'data';dest.mkdir(exist_ok=True)
    tmp=dest/'latest.tmp';tmp.write_text(json.dumps(payload,allow_nan=False));os.replace(tmp,dest/'latest.json')
if __name__=='__main__': main()
