"""Recover missing closed minutes using a separate database connection."""
import time
from .orderflow_service import OrderFlowService
from .orderflow_pg import PostgresOrderFlowStore

def recover_once(conn, lookback=60, max_minutes=5, max_pages=100):
    if not 1 <= max_minutes <= lookback <= 1440:
        raise ValueError("invalid recovery bounds")
    store = PostgresOrderFlowStore(conn)
    store.initialize()
    service = OrderFlowService(store=store)
    end = int(time.time())//60-2
    start = end-lookback
    present = {r[0] for r in conn.execute(
        "SELECT m.minute FROM public.btc_orderflow_minute_v1 m JOIN public.btc_orderflow_profile_v1 p USING (minute) WHERE m.minute >= %s AND m.minute < %s",
        (start,end)).fetchall()}
    missing = [m for m in range(start,end) if m not in present]
    if not missing:
        return {"missing":0,"recovered":0}
    first = missing[0]
    stop = first+1
    while stop in missing and stop-first < max_minutes:
        stop += 1
    cursor = service.fetch_page.first_at((first-1)*60000)
    if cursor is None:
        return {"missing":len(missing),"recovered":0}
    ok = service.recover(cursor,first,stop,max_pages=max_pages)
    return {"missing":len(missing),"recovered":stop-first if ok else 0}
