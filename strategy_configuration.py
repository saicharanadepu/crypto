import json, hashlib
from pathlib import Path
from datetime import datetime,timezone
PATH=Path(__file__).resolve().parent/"data"/"strategy_configuration.json"
FRAMES=["1M","5M","15M","30M","1H","4H","6H","12H","1D","1W"]
def load():
    return json.loads(PATH.read_text()) if PATH.exists() else {"rules":{},"history":[]}
def resolve(asset,sid,config=None):
    config=load() if config is None else config
    asset=asset.upper()
    if asset in ("BTCUSDT","ETHUSDT","SOLUSDT","ZECUSDT"): asset=asset[:-4]
    out={"enabled":True,"frames":FRAMES,"directions":["Long","Short"],"version":"default"}
    for scope in ("ALL",asset):
        out.update(config["rules"].get(scope+":"+sid,{}))
    return out
def allowed(asset,sid,tf,side,config=None):
    r=resolve(asset,sid,config)
    return r["enabled"] and tf.upper() in r["frames"] and ("Long" if side==1 else "Short") in r["directions"]
def render():
    import streamlit as st
    from smc_strategy_registry import STRATEGIES
    from altcoin_asset_intelligence import universe
    st.subheader("Strategy Configuration")
    st.caption("Global defaults and per-coin overrides. Existing trades retain their original settings.")
    config=load()
    scope=st.selectbox("Apply to",list(dict.fromkeys(["ALL","BTC","ETH","SOL","ZEC",*universe()])))
    models={**{k:v[0] for k,v in STRATEGIES.items()},"PAT01":"Historical analog breakout","PAT02":"Historical swing breakout"}
    sid=st.selectbox("Strategy",list(models),format_func=lambda k:k+" — "+models[k])
    r=resolve(scope,sid,config)
    with st.form("strategy_editor"):
        enabled=st.checkbox("Enabled",value=r["enabled"])
        frames=st.multiselect("Timeframes",FRAMES,default=r["frames"])
        directions=st.multiselect("Directions",["Long","Short"],default=r["directions"])
        save=st.form_submit_button("Prepare configuration")
    if save:
        rule=dict(enabled=enabled,frames=frames,directions=directions)
        rule["version"]=hashlib.sha256(json.dumps(rule,sort_keys=True).encode()).hexdigest()[:12]
        key=scope+":"+sid
        config["history"].append(dict(key=key,previous=config["rules"].get(key),updated_at=datetime.now(timezone.utc).isoformat(),new=rule))
        config["rules"][key]=rule
        st.session_state["strategy_config_export"]=json.dumps(config,indent=2)
    if "strategy_config_export" in st.session_state:
        st.download_button("Download configuration JSON",st.session_state["strategy_config_export"],"strategy_configuration.json",mime="application/json")
        st.info("Commit this file to data/strategy_configuration.json on main to activate it for scheduled scanners. Download alone does not activate settings.")
    st.write("Active repository configuration")
    st.json(config["rules"])
    st.write("Version history")
    st.json(config["history"][-20:])
