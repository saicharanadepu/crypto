"""Synthetic benchmark, not a production latency measurement."""
import json
from time import perf_counter
from candle_cache_v2 import Candle,CandleCache

def benchmark(consumers=308,bars=500):
    source=[Candle(i*60,100,102,98,100) for i in range(bars)]
    calls=0
    def fetch(*args):
        nonlocal calls
        calls+=1
        return list(source)
    start=perf_counter()
    baseline=[fetch() for _ in range(consumers)]
    baseline_time=perf_counter()-start
    baseline_calls=calls
    calls=0
    cache=CandleCache(max_bars=bars)
    start=perf_counter()
    for i in range(consumers):
        result=cache.recover("synthetic","BTC",60,0,bars*60,fetch,bars*60)
        assert result==baseline[i]
    shared_time=perf_counter()-start
    return dict(consumers=consumers,bars=bars,baseline_fetches=baseline_calls,
        shared_fetches=calls,fetch_reduction=1-calls/baseline_calls,
        baseline_seconds=baseline_time,shared_seconds=shared_time,
        scope="Synthetic in-process cache; excludes network, database and UI")

if __name__=="__main__":
    print(json.dumps(benchmark(),indent=2))
