"""Server-side configuration access; caller must authenticate administrator."""
def read_configuration(conn):
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("SELECT symbol,enabled,revision,enabled_at FROM public.futures_paper_configuration ORDER BY symbol")
            return [dict(zip(("symbol","enabled","revision","enabled_at"),r)) for r in cur.fetchall()]

def save_configuration(conn, changes, active_contracts):
    """Atomic compare-and-swap. Disable existing contracts even if delisted."""
    changes=list(changes)
    if len({c["symbol"] for c in changes})!=len(changes):
        raise ValueError("Duplicate configuration symbol")
    with conn.transaction():
        with conn.cursor() as cur:
            for c in sorted(changes,key=lambda c:c["symbol"]):
                symbol,enabled,revision=c["symbol"],c["enabled"],c["revision"]
                if type(enabled) is not bool:
                    raise ValueError("Invalid enabled flag")
                if (enabled or revision is None) and symbol not in active_contracts:
                    raise ValueError("Contract is not verified active")
                if revision is None:
                    cur.execute("""INSERT INTO public.futures_paper_configuration(symbol,enabled)
                        VALUES (%s,false) ON CONFLICT DO NOTHING RETURNING revision""",(symbol,))
                    if enabled:
                        raise ValueError("New coins must be added disabled")
                else:
                    cur.execute("SELECT enabled FROM public.futures_paper_configuration WHERE symbol=%s AND revision=%s FOR UPDATE",(symbol,revision))
                    previous=cur.fetchone()
                    if previous is None:
                        raise RuntimeError("Configuration changed; reload and retry")
                    cur.execute("""UPDATE public.futures_paper_configuration SET enabled=%s,
                        enabled_at=CASE WHEN %s AND NOT enabled THEN now() ELSE enabled_at END,
                        revision=revision+1,updated_at=now()
                        WHERE symbol=%s AND revision=%s RETURNING revision""",
                        (enabled,enabled,symbol,revision))
                if cur.fetchone() is None:
                    raise RuntimeError("Configuration changed; reload and retry")
                if not enabled and revision is not None:
                    # Same transaction and lock ordering as entry persistence.
                    cur.execute("""UPDATE public.paper_trade_futures_v3
                        SET status='CANCELLED',revision=revision+1,updated_at=now(),
                        payload=payload || jsonb_build_object('status','CANCELLED','cancel_reason','coin_disabled')
                        WHERE asset=%s AND status='PENDING' AND NOT filled
                        AND mode='Forward paper'""",(symbol[:-4],))
                if enabled and revision is not None and not previous[0]:
                    # Mark existing checkpoints for forward-only resumption by worker.
                    cur.execute("""UPDATE public.paper_scan_checkpoint_futures_v3
                        SET revision=revision+1,updated_at=now()
                        WHERE asset=%s""",(symbol[:-4],))

def remove_configuration(conn,symbol,revision):
    """Remove only a disabled configuration; retain ledger and checkpoints."""
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("""DELETE FROM public.futures_paper_configuration
                WHERE symbol=%s AND revision=%s AND NOT enabled RETURNING symbol""",(symbol,revision))
            if cur.fetchone() is None:
                raise RuntimeError("Disable coin first or reload changed configuration")
