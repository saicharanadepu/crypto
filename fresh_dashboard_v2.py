"""Read-only fresh ledger reporting; never infer outcomes from live quotes."""
from collections import Counter

def summarize(rows, side=None, timeframe=None):
    counts=Counter()
    excluded=Counter()
    seen=set()
    for row in rows:
        if row["mode"]!="Forward paper" or not row["filled"]:
            continue
        if side is not None and row["side"]!=side:
            continue
        if timeframe is not None and row["timeframe"]!=timeframe:
            continue
        if row["setup_id"] in seen:
            raise ValueError("Duplicate ledger identity")
        seen.add(row["setup_id"])
        status=row["status"]
        label={"TP2":"PASS","SL":"FAIL","PENDING":"OPEN"}.get(status)
        if label is None:
            excluded[status]+=1
        else:
            counts[label]+=1
    closed=counts["PASS"]+counts["FAIL"]
    return dict(PASS=counts["PASS"],FAIL=counts["FAIL"],OPEN=counts["OPEN"],
                win_rate=100*counts["PASS"]/closed if closed else None,
                excluded_terminal=dict(excluded))

def read_fresh_rows(conn,asset):
    if asset not in ("BTC","ETH","SOL","ZEC"):
        raise ValueError("Unsupported asset")
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("""SELECT payload,setup_id,asset,timeframe,side,mode,status,filled,revision
                FROM public.paper_trade_fresh_v2 WHERE asset=%s ORDER BY signal_close,setup_id""",(asset,))
            return tuple(dict(p,setup_id=i,asset=a,timeframe=t,side=s,mode=m,status=z,filled=f,revision=r)
                         for p,i,a,t,s,m,z,f,r in cur.fetchall())


def summarize_matrix(rows):
    """Return stable asset/timeframe/side summaries for read-only dashboards."""
    groups={}
    for row in rows:
        if row.get("mode")!="Forward paper" or not row.get("filled"):
            continue
        key=(row["asset"],row["timeframe"],row["side"])
        groups.setdefault(key,[]).append(row)
    return {
        f"{asset}|{timeframe}|{side}": summarize(group)
        for (asset,timeframe,side),group in sorted(groups.items())
    }
