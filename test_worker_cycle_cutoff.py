from contextlib import nullcontext
import pandas as pd
import fresh_market_worker_v2 as worker
import futures_config_worker_gate as gate

def test_cycle_cutoff_and_reference_cache(monkeypatch):
    monkeypatch.setenv("PAPER_HOST_GROUP","all")
    monkeypatch.setattr(gate,"enabled_contracts",lambda conn:{"ADAUSDT":(1,0),"LINKUSDT":(1,0),"SOLUSDT":(1,0)})
    monkeypatch.setattr(gate,"exit_only_scopes",lambda conn:())
    class Conn:
        def transaction(self):
            return nullcontext()
    times=iter([179,180,181,182])
    calls=[]
    cutoffs=[]
    def fetch(step,asset):
        calls.append((step,asset))
        return pd.DataFrame({"timestamp":[0,60,120]})
    def selected(conn,fetch,clock,group,enabled,exits):
        cutoffs.append(clock())
        frame=fetch(60,"BTC")
        assert frame.timestamp.tolist()==[0,60,120]
        assert frame.loc[frame.timestamp+60<=clock(),"timestamp"].tolist()==[0,60]
        frame.loc[0,"timestamp"]=-1
        return {},{}
    monkeypatch.setattr(worker,"_run_selected",selected)
    assert worker.run_cycle(Conn(),fetch=fetch,clock=lambda:next(times))==({}, {})
    assert cutoffs==[179,179,179]
    assert calls==[(60,"BTC")]
