"""Shadow dashboard read model. All panels consume the same snapshot."""
from dataclasses import dataclass
from copy import deepcopy

@dataclass(frozen=True)
class TradeSnapshot:
    rows: tuple
    def active(self, side=None):
        return tuple(deepcopy(r) for r in self.rows
                     if r["mode"]=="Forward paper" and r["status"]=="PENDING"
                     and r["filled"] and (side is None or r["side"]==side))
    def closed(self):
        return tuple(deepcopy(r) for r in self.rows
                     if r["mode"]=="Forward paper" and r["filled"]
                     and r["status"] in ("SL","TP2","TP3","EXPIRED")
                     and r.get("exit_price") is not None)
    def counts(self):
        return {"long":len(self.active("Long")),"short":len(self.active("Short")),
                "closed":len(self.closed())}

def read_snapshot(conn, asset, timeframe=None):
    sql="SELECT payload FROM paper_trade_v2 WHERE asset=%s"
    params=[asset]
    if timeframe is not None:
        sql+=" AND timeframe=%s"
        params.append(timeframe)
    sql+=" ORDER BY signal_close,setup_id"
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(sql,params)
            return TradeSnapshot(tuple(deepcopy(r[0]) for r in cur.fetchall()))

def quote_health(trade, quote):
    """Never hide a ledger-open trade or infer an exit from a quote."""
    if trade.get("coverage_gap"):
        return "Historical coverage gap"
    if quote is None:
        return "Live quote unavailable"
    sign=1 if trade["side"]=="Long" else -1
    if sign*(quote.price-trade["stop"])<=0 or sign*(quote.price-trade["tp2_price"])>=0:
        return "Boundary crossed; awaiting verified execution"
    return "Monitoring"


def outcome_label(trade):
    if trade.get("filled") is not True:
        return None
    return {"TP2":"PASS","TP3":"PASS","SL":"FAIL","PENDING":"OPEN","GAP":"GAP","EXPIRED":"EXPIRED"}.get(trade.get("status"),"UNKNOWN")


def performance(rows):
    """Consistent production reporting: only filled forward trades count.
    TP2=PASS, SL=FAIL, filled PENDING=OPEN. GAP/EXPIRED stay in
    operational exceptions and never inflate win-rate denominators.
    """
    from collections import Counter
    counts=Counter()
    exceptions=Counter()
    ids=set()
    for trade in rows:
        if trade.get("mode")!="Forward paper":
            continue
        setup_id=trade.get("setup_id")
        if setup_id in ids:
            raise ValueError("Duplicate setup_id in production snapshot")
        ids.add(setup_id)
        status=trade.get("status")
        if status=="CANCELLED":
            exceptions["INVALID_FILLED_CANCELLED" if trade.get("filled") else "CANCELLED_UNFILLED"]+=1
            continue
        if status=="PENDING" and not trade.get("filled"):
            exceptions["UNFILLED_ENTRY"]+=1
            continue
        if not trade.get("filled"):
            continue
        label=outcome_label(trade)
        if label in ("PASS","FAIL","OPEN"):
            counts[label]+=1
        elif status in ("GAP","EXPIRED"):
            exceptions[status]+=1
        else:
            exceptions[status or "UNKNOWN"]+=1
    closed=counts["PASS"]+counts["FAIL"]
    return {"PASS":counts["PASS"],"FAIL":counts["FAIL"],"OPEN":counts["OPEN"],
            "win_rate":100*counts["PASS"]/closed if closed else None,
            "exceptions":dict(exceptions)}
