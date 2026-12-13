"""Source-derived policy manifest, not an executable strategy or activation flag."""
from types import MappingProxyType

FLAG_COMMON = MappingProxyType(dict(mode="breakout", rr=2, atr_buffer=.5,
    base_rule="rsi_slope", regime=True, fee_bps=5, slippage_bps=2,
    reference_setup="15m", replay="phase3069_replay.replay",
    max_setup_bars=50))
POLICIES = MappingProxyType({
    "bull_flag": MappingProxyType(dict(side=1, entry="vwap", gate="profit",
        warning="imb_regime_momentum", trail="bal_none_60_0.35_0.25_0")),
    "bear_flag": MappingProxyType(dict(side=-1, entry="vwap_and_rvol_gt_1.5",
        gate="profit", warning="imb_cvd", trail="loss_confirmed")),
    "double_top": MappingProxyType(dict(side=-1, version="3.08.15",
        rule="momentum", cohort="A_original", mode="retest", min_net_r=0,
        source_sha256="1ba24865610cba7c16c1c2db2ccd0554fdf161eb59f264bfe3fd42e6bd90b606",
        research_only=True, real_enabled=False)),
})
REQUIRED_FLOW_COLUMNS = ("buy","sell","volume","notional","high","low",
    "delta","cvd_change","rvol","vwap","poc","imbalance",
    "low_buy","low_sell","high_buy","high_sell","stack_up","stack_down",
    "diagonal_up","diagonal_down","session_poc","session_val","session_vah","hvn","lvn")
def missing_flow_columns(columns):
    return tuple(c for c in REQUIRED_FLOW_COLUMNS if c not in columns)
