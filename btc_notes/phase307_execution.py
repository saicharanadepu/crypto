"""Paper execution adapter. Caller owns database transaction and validated signals."""
from decimal import Decimal as D
from .phase307_risk import size
from .phase307_lifecycle import step
from .phase307_margin_execution import validate_entry

def open_position(ledger, portfolio, signal_id, configuration, signal, quote,
                  equity, risk_fraction, maintenance_rate, opened_ms):
    if ledger.active(portfolio) is not None:
        return False
    side=signal["side"]
    sizing=size(equity,quote,signal["stop"],side,risk_fraction)
    entry=sizing["entry"]
    stop=D(str(signal["stop"]))
    target=entry+side*D(str(signal["rr"]))*abs(entry-stop)
    if target<=0:
        return False
    state=dict(side=side,entry=str(entry),stop=str(stop),target=str(target),
        quantity=str(sizing["quantity"]),remaining=str(sizing["quantity"]),
        margin=str(sizing["margin"]),maintenance_rate=str(maintenance_rate),
        close_fee_rate="0.0005",net="0",fees="0",closed=False,
        last_bar=-1,opened_ms=opened_ms)
    timeout=signal.get("timeout_ms")
    if timeout is not None:
        if int(timeout)<=opened_ms:
            return False
        state["timeout_ms"]=int(timeout)
    if not validate_entry(state,quote):
        return False
    return ledger.open(portfolio,signal_id,configuration,state,opened_ms)

def advance_position(ledger, portfolio, bar):
    active=ledger.active(portfolio)
    if active is None:
        return False
    signal_id,configuration,state,opened_ms,revision=active
    if int(bar["timestamp"])<opened_ms:
        return False
    updated=step(state,bar)
    if updated==state:
        return False
    closed_ms=int(bar["timestamp"])+60000 if updated.get("closed") else None
    return ledger.update(portfolio,signal_id,revision,updated,closed_ms) is not None


def open_from_balance(ledger, portfolio, signal_id, configuration, signal, quote,
                      risk_fraction, maintenance_rate, opened_ms):
    """Transaction-scoped lock prevents concurrent balance-based entry decisions."""
    from .phase307_performance import performance
    with ledger.conn.transaction():
        ledger.conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                            ("btc_phase307:"+portfolio,))
        if ledger.active(portfolio) is not None:
            return False
        metrics=performance(ledger.conn,portfolio)
        equity=metrics["balance"]
        if equity<=0:
            return False
        return open_position(ledger,portfolio,signal_id,configuration,signal,quote,
                             equity,risk_fraction,maintenance_rate,opened_ms)
