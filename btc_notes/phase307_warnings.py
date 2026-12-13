"""Phase3069 reference warnings. Inputs must be aligned completed 15m observations."""
import pandas as pd
import numpy as np

def warnings(b,o,x,m,side):
    if side not in (1,-1) or not b.index.equals(o.index) or not b.index.equals(x.index):
        raise ValueError("invalid alignment or side")
    if "price_quarantined" not in o:
        raise ValueError("quarantine status required")
    q=o.price_quarantined.astype(bool)
    valid=~q & o.volume.notna()
    cvd_valid=~q.rolling(4,min_periods=1).max().astype(bool)
    vwap_valid=~q.groupby(o.index.floor("D")).cummax()
    imb=o["diagonal_down" if side==1 else "diagonal_up"].gt(0)&valid
    mom=side*x.momentum<0
    structure=x[f"structure_break_{side}"].fillna(False)
    opposite=(side*(b.close-o.vwap)<0)&vwap_valid
    flow=imb & (side*o.cvd_change<0)&cvd_valid
    mm=m.resample("5min",label="right",closed="left").agg({"close":"last","high":"max","low":"min"})
    count=m.close.resample("5min",label="right",closed="left").count()
    complete=count.eq(5).rolling(4).sum().eq(4)
    br=mm.close.lt(mm.low.shift().rolling(3).min()) if side==1 else mm.close.gt(mm.high.shift().rolling(3).max())
    micro=(br&complete).reindex(b.index+pd.Timedelta(minutes=15),fill_value=False).set_axis(b.index)
    return pd.DataFrame(dict(loss_structure=structure,loss_momentum=mom,
        loss_micro=micro,loss_flow=flow,loss_context=opposite,
        profit_warning=imb&opposite&mom if side==1 else flow),index=b.index)

def profit_exit(peak_close,close_r,warning,closed_15m):
    if not closed_15m or not np.isfinite([peak_close,close_r]).all():
        return None
    if warning is not None and not pd.isna(warning) and bool(warning) and peak_close>=.5 and close_r>0 and peak_close-close_r>=.25:
        return dict(action="exit",fraction=1.,reason="profit",execute="next_minute_open")
    return None
