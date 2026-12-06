"""Stable research identities. Planned models must not emit signals."""
STRATEGIES = {
    "SMC01": ("Strict", "implemented"),
    "SMC02": ("Early reversal", "implemented"),
    "SMC03": ("Momentum", "implemented"),
    "SMC04": ("FVG retest", "implemented"),
    "SMC05": ("OB retest", "implemented"),
    "SMC06": ("Sequential retest", "implemented"),
    "SMC07": ("Continuation", "implemented"),
    "SMC08": ("External structure reversal", "planned"),
    "SMC09": ("Internal structure continuation", "planned"),
    "SMC10": ("Equal highs/lows liquidity sweep", "planned"),
    "SMC11": ("Inducement and protected swing", "planned"),
    "SMC12": ("Breaker block retest", "planned"),
    "SMC13": ("Mitigation block retest", "planned"),
    "SMC14": ("Inverse FVG reversal", "planned"),
    "SMC15": ("Premium discount OTE", "planned"),
    "SMC16": ("Session liquidity sweep", "planned"),
    "SMC17": ("CISD reversal", "planned"),
    "SMC18": ("Balanced price range retest", "planned"),
}
def strategy_id(name):
    return next(k for k,(n,status) in STRATEGIES.items() if n==name and status=="implemented")
