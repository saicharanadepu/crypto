"""Synthetic diagnostic benchmark; never connects to production."""
import json
import gc
import tracemalloc
from worker_performance import measure_cycle

def main():
    def fetch(step, asset):
        return [(i*step,100.0,101.0,99.0,100.0) for i in range(1000)]
    def cycle(conn, fetch):
        for asset in ("BTC","ETH","ZEC","SOL","LINK"):
            for step in (60,180,300,900,3600,14400):
                rows=fetch(step,asset)
                assert len(rows)==1000
        return {},{}
    tracemalloc.start()
    try:
        for i in range(20):
            gc.collect()
            tracemalloc.reset_peak()
            _,metrics=measure_cycle(None,fetch,cycle=cycle)
            assert metrics["provider_calls"]==30
            print(json.dumps(dict(cycle=i+1,**metrics),sort_keys=True))
    finally:
        tracemalloc.stop()

if __name__=="__main__":
    main()
