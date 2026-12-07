"""Plan incremental scans without changing strategy calculations."""
from candle_cache_v2 import CoverageGap

def plan_scan(bars, step, checkpoint=None, warmup=99, window=500):
    if step<=0 or warmup<0 or window<=warmup:
        raise ValueError("Invalid scan configuration")
    stamps=[int(b.timestamp) for b in bars]
    if any(b-a!=step for a,b in zip(stamps,stamps[1:])):
        raise CoverageGap("Noncontiguous scan input")
    if not stamps:
        return []
    if checkpoint is not None:
        if (stamps[0]-checkpoint)%step:
            raise CoverageGap("Checkpoint interval mismatch")
        if checkpoint<stamps[0]-step:
            raise CoverageGap("Missing candles after checkpoint")
        if checkpoint>=stamps[-1]:
            return []
        first=next(i for i,t in enumerate(stamps) if t>checkpoint)
        if first<warmup:
            raise CoverageGap("Insufficient historical warmup")
    else:
        first=warmup
    return [(stamps[i],bars[max(0,i-window+1):i+1]) for i in range(first,len(bars))]

def run_incremental(bars, step, checkpoint, evaluate, persist, **kwargs):
    """Persist each result and its checkpoint atomically via caller callback.
    Evaluation must be side-effect free; persistence must compare expected checkpoint.
    """
    for stamp,window in plan_scan(bars,step,checkpoint,**kwargs):
        result=evaluate(window)
        persist(checkpoint,stamp,result)
        checkpoint=stamp
    return checkpoint
