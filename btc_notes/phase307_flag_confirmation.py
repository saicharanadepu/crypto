"""Reference flag entry predicates from phase303 and phase3069."""
import pandas as pd

def features(b):
    c=b.close
    d=c.diff()
    g=d.clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    l=(-d.clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    x=pd.DataFrame(index=b.index)
    x["rsi"]=(100-100/(1+g/l)).mask((g==0)&(l==0),50)
    x["slope"]=x.rsi.diff(3)
    x["momentum"]=c.pct_change(5)
    return x

def confirm(side, regime, close, slope, vwap, rvol, quarantined):
    if side not in (1,-1):
        raise ValueError("invalid side")
    if str(regime).upper() not in ("TREND","PULLBACK"):
        return False,"regime_reject"
    if pd.isna(slope) or not side*slope>0:
        return False,"indicator_reject:rsi_slope"
    if quarantined is None or pd.isna(quarantined) or quarantined:
        return False,"flow_quarantine"
    if pd.isna(close) or pd.isna(vwap) or not side*(close-vwap)>0:
        return False,"vwap_reject"
    if side==-1 and (pd.isna(rvol) or not rvol>1.5):
        return False,"rvol_reject"
    return True,"confirmed"
