import os
import streamlit as st
from futures_paper_configuration import read_configuration, save_configuration, remove_configuration

def render():
    st.subheader("Altcoin Paper Trading Configuration")
    st.caption("Only enabled coins may generate new paper entries. Market scanning is independent.")
    # Fail closed until the deployment provides an authenticated admin identity.
    admin=os.environ.get("PAPER_CONFIG_ADMIN_EMAIL","").strip().lower()
    user=getattr(st,"user",None)
    if not admin or not getattr(user,"is_logged_in",False) or str(getattr(user,"email","")).lower()!=admin:
        st.info("Administrator sign-in required to edit paper trading configuration.")
        return
    try:
        import psycopg
        from engine import BASES,markets
        active=set(markets(next(iter(BASES.values()))))-{"BTCUSDT","ETHUSDT","ZECUSDT","XAUUSDT","XAUTUSDT"}
        with psycopg.connect(os.environ["PAPER_CONFIG_DSN"],connect_timeout=5) as conn:
            rows=read_configuration(conn)
        existing={r["symbol"]:r for r in rows}
        st.metric("Enabled coins",sum(r["enabled"] for r in rows))
        add=st.multiselect("Add futures contracts",sorted(active-set(existing)))
        if st.button("Add selected coins",disabled=not add):
            with psycopg.connect(os.environ["PAPER_CONFIG_DSN"],connect_timeout=5) as conn:
                save_configuration(conn,[dict(symbol=s,enabled=False,revision=None) for s in add],active)
            st.rerun()
        if not rows:
            st.info("No configured coins. Add contracts to begin.")
            return
        removable=[s for s,r in existing.items() if not r["enabled"]]
        with st.expander("Remove disabled coin"):
            if removable:
                remove=st.selectbox("Coin to remove",removable)
                confirm=st.checkbox("Remove configuration only; preserve trade history")
                if st.button("Remove coin",disabled=not confirm):
                    with psycopg.connect(os.environ["PAPER_CONFIG_DSN"],connect_timeout=5) as conn:
                        remove_configuration(conn,remove,existing[remove]["revision"])
                    st.rerun()
            else:
                st.caption("Disable a coin before removing it.")
        with st.form("paper_config_editor"):
            desired=st.multiselect("Enabled paper trading coins",sorted(existing),default=[s for s,r in existing.items() if r["enabled"]])
            action=st.radio("Bulk action",["Use selection","Enable all active","Disable all"],horizontal=True)
            submit=st.form_submit_button("Save configuration")
        if submit:
            selected=set(desired) if action=="Use selection" else (set(existing)&active if action=="Enable all active" else set())
            changes=[dict(symbol=s,enabled=s in selected,revision=r["revision"]) for s,r in existing.items() if r["enabled"]!=(s in selected)]
            with psycopg.connect(os.environ["PAPER_CONFIG_DSN"],connect_timeout=5) as conn:
                save_configuration(conn,changes,active)
            st.rerun()
    except Exception:
        st.error("Configuration unavailable or changed concurrently. Reload and retry; no fallback is used.")
