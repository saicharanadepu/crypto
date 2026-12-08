"""Worker configuration gate; use within the same transaction as entry writes."""
def enabled_contracts(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT symbol,revision,enabled_at FROM public.futures_paper_configuration WHERE enabled ORDER BY symbol")
        return {s:(r,t) for s,r,t in cur.fetchall()}

def require_entry_permission(cur, asset, expected_revision, signal_close):
    cur.execute("""SELECT enabled,revision,EXTRACT(EPOCH FROM enabled_at)
        FROM public.futures_paper_configuration WHERE symbol=%s FOR SHARE""",(asset+"USDT",))
    row=cur.fetchone()
    if not row or not row[0] or row[1]!=expected_revision or row[2] is None or signal_close<row[2]:
        raise RuntimeError("Paper entry disabled, stale configuration or pre-activation signal")

def exit_only_scopes(conn):
    with conn.cursor() as cur:
        cur.execute("""SELECT DISTINCT t.asset,t.timeframe FROM public.paper_trade_futures_v3 t
            LEFT JOIN public.futures_paper_configuration c ON c.symbol=t.asset||'USDT'
            WHERE t.status='PENDING' AND t.filled
            AND t.asset NOT IN ('BTC','ETH','ZEC','XAU','XAUT')
            AND (t.timeframe='1M' OR NOT COALESCE(c.enabled,false)) ORDER BY t.asset,t.timeframe""")
        return tuple(cur.fetchall())
