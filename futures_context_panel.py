import streamlit as st
from futures_market_intelligence import snapshot
from futures_market_context import history, context

def render(symbol):
    if not st.checkbox("Show futures market intelligence", key="futures_context_"+symbol):
        return
    current=snapshot(symbol)
    historical=history(symbol)
    summary=context(historical)
    def fmt(value, pattern):
        return "Unavailable" if value is None else format(value,pattern)
    a,b,c=st.columns(3)
    rate=current["funding_rate"]
    a.metric("Funding rate",fmt(None if rate is None else rate*100,".4f")+"%" if rate is not None else "Unavailable")
    b.metric("Open interest",fmt(current["open_interest"],",.2f"))
    c.metric("Mark price (USDT)",fmt(current["mark_price"],",.4f"))
    change=summary["oi_change_pct"]
    if change is not None:
        st.caption(f"Open interest change: {change:+.2f}% over {summary['oi_window_hours']:.0f} hours")
    if current["errors"] or historical["errors"]:
        st.warning("Some futures data is unavailable. No spot fallback is used.")
    st.caption("Market context only. Price/OI divergence requires aligned price history and is not inferred here.")
