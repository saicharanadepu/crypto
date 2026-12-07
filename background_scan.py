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

    from scan_worker import scan
    frame,_=scan(AUTO,pairs,lambda i,n,p: print(f'{i}/{n} {p}',flush=True))
    rows=frame.to_dict(orient='records')
    count=sum(r['Signal']!='NO DATA' for r in rows)
    if not count: raise RuntimeError('No valid market data; preserve previous successful snapshot')
    # Reject catastrophic partial refreshes rather than replacing healthy data.
    if count/len(pairs)<0.75:
        raise RuntimeError(f'Market coverage degraded: {count}/{len(pairs)}; preserving previous snapshot')
    stamp=datetime.now(timezone.utc).isoformat()
    payload={'timestamp':stamp,'tracked':len(pairs),'analyzed':count,'coverage_ratio':count/len(pairs),'missing_pairs':len(pairs)-count,'rows':json.loads(pd.DataFrame(rows).to_json(orient='records'))}
    dest=root/'data';dest.mkdir(exist_ok=True)
    tmp=dest/'latest.tmp';tmp.write_text(json.dumps(payload,allow_nan=False));os.replace(tmp,dest/'latest.json')
if __name__=='__main__': main()
