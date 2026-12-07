import numpy as np
import pandas as pd
import pytest
from backtesting_lab.runner import run_batch
from backtesting_lab.context import build_context
from smc_strategy_registry import STRATEGIES, configuration_ids

def test_all_configurations(tmp_path):
    start=1736121600
    warm=((start-345600)//604800)*604800+345600-20*604800
    end=start+60
    t=np.arange(warm,end,60)
    p=95000+1000*np.sin(np.arange(len(t))/73)+200*np.sin(np.arange(len(t))/7)
    data=pd.DataFrame(dict(timestamp=t,open=p,high=p+30,low=p-30,close=p+5,volume=10.))
    context=build_context(data)
    for sid in sorted(configuration_ids()):
        parts=sid.split(":")
        result=run_batch(data,STRATEGIES[parts[0]][0],start=start,end=end,limit=1,variant=parts[1] if len(parts)>1 else None,liquidity=len(parts)>2,db=tmp_path/"results.sqlite3",prepared_context=context,peer=data if parts[0]=="DOW09" else None)
        assert result["strategy"]==sid
        assert result["exhausted"]
