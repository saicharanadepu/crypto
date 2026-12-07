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
                     and r["status"] in ("SL","TP2","EXPIRED")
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
