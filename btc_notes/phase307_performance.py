"""Paper portfolio metrics; closed-trade drawdown, not intratrade drawdown."""
from decimal import Decimal as D
from .phase307_capital import INITIAL_EQUITY

def performance(conn, portfolio, mark=None):
    rows=conn.execute("""SELECT state,closed_ms FROM public.btc_phase307_paper_positions
        WHERE portfolio=%s ORDER BY closed_ms NULLS LAST,signal_id""",(portfolio,)).fetchall()
    balance=peak=INITIAL_EQUITY
    drawdown=D(0)
    wins=losses=breakeven=0
    gains=loss_total=fees=D(0)
    active=None
    for state,closed in rows:
        net=D(state.get("net","0"))
        fees+=D(state.get("fees","0"))
        balance+=net
        if closed is None:
            active=state
            continue
        wins+=int(net>0); losses+=int(net<0); breakeven+=int(net==0)
        gains+=max(net,D(0)); loss_total+=max(-net,D(0))
        peak=max(peak,balance)
        drawdown=max(drawdown,(peak-balance)/peak)
    count=wins+losses+breakeven
    margin=unrealized=D(0)
    if active:
        remaining=D(active["remaining"])
        margin=D(active["margin"])*remaining/D(active["quantity"])
        if mark is not None:
            unrealized=active["side"]*(D(str(mark))-D(active["entry"]))*remaining
    equity=balance+unrealized
    return dict(initial=INITIAL_EQUITY,balance=balance,equity=equity,
        realized_net=balance-INITIAL_EQUITY,unrealized=unrealized if mark is not None or not active else None,
        margin=margin,available_realized_balance=balance-margin,fees=fees,
        trades=count,wins=wins,losses=losses,breakeven=breakeven,
        win_rate=D(wins)/count if count else None,
        profit_factor=gains/loss_total if loss_total else None,
        realized_roi=(balance-INITIAL_EQUITY)/INITIAL_EQUITY,
        closed_drawdown=drawdown,active=int(active is not None),
        equity_mark_complete=not active or mark is not None)
