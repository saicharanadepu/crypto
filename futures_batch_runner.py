"""Batch orchestration; caller supplies a validated futures scope executor."""
import time
from futures_altcoin_registry import batches, scopes

def run_batches(conn, assets, execute_batch, *, batch_size=2, delay=1.0, sleeper=time.sleep):
    if delay<0:
        raise ValueError("Negative batch delay")
    results={}
    failures={}
    planned=batches(assets,batch_size)
    for i,batch in enumerate(planned):
        try:
            # Executor must load persisted checkpoints and reconcile exits first.
            completed,errors=execute_batch(conn,scopes(batch))
            results.update(completed)
            failures.update(errors)
        except Exception as exc:
            for scope in scopes(batch):
                failures[scope]=type(exc).__name__
            # Never advance failed checkpoints here.
        if i+1<len(planned):
            sleeper(delay)
    return results,failures
