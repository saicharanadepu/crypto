"""Opt-in fresh scan loop. No activation or production scheduling."""
from copy import deepcopy
from smc_monitor import FRAMES, scan
from fresh_worker_adapter_v2 import load_scope, commit_scope

def run_scope(conn,asset,tf,frame,contexts,peer,now_epoch):
    checkpoint,rows=load_scope(conn,asset,tf)
    _,last,_=checkpoint
    step=FRAMES[tf]
    data=frame[frame.timestamp+step<=now_epoch].sort_values("timestamp").reset_index(drop=True)
    stamps=[int(t) for t in data.timestamp]
    if any(b-a!=step for a,b in zip(stamps,stamps[1:])):
        raise ValueError("Candle coverage gap or duplicate")
    epochs=[t for t in stamps if t>last]
    if not epochs:
        return 0
    if epochs[0]!=last+step or stamps.index(epochs[0])<99:
        raise ValueError("Missing checkpoint continuity or strategy warmup")
    before={r["setup_id"]:deepcopy(r) for r in rows}
    scan(data,asset,tf,rows,"Forward paper",contexts=contexts,peer=peer,checkpoint=last)
    changed=[r for r in rows if before.get(r["setup_id"])!=r]
    commit_scope(conn,asset,tf,checkpoint,epochs,changed)
    return len(epochs)
