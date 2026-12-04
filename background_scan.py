import json
import os
from pathlib import Path
from datetime import datetime,timezone
import pandas as pd
from providers import Router,AUTO
from engine import analyze
from zones import zones
from intelligence import intelligence
from timeframes import multi

def main():
    root=Path(__file__).resolve().parent
    pairs=list(dict.fromkeys((root/'pairs.txt').read_text().split()+['BTCUSDT','ETHUSDT','SOLUSDT','LINKUSDT','AAVEUSDT']))
    router=Router(AUTO)
    rows=[]
    for pair in pairs:
        row={'Pair':pair,'Signal':'NO DATA','Data source':None,'Data status':'Unavailable'}
        try:
            d,h,source,symbol,notes=router.load(pair)
            row.update({**analyze(d,h),**zones(d,h),**intelligence(d,h),**multi(d,h)})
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
