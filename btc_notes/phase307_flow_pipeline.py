"""Fail-closed feature assembly for explicitly supplied closed bar intervals."""
import pandas as pd
from .phase307_flow_features import profile, rolling_features
from .phase307_footprint import footprint

def build_flow(store, intervals, decision_ms):
    records=[]
    stamps=[]
    session=pd.Series(dtype=float)
    previous=None
    day=None
    for start,end in intervals:
        if end<=start or end*60000>decision_ms or (previous is not None and start!=previous):
            return None
        stamp=pd.Timestamp(start*60,unit="s",tz="UTC")
        # Daily-session parity for bars crossing midnight requires a separate policy.
        if (pd.Timestamp((end*60)-1,unit="s",tz="UTC").normalize()!=stamp.normalize()):
            return None
        if day!=stamp.normalize():
            if stamp!=stamp.normalize():
                return None
            session=pd.Series(dtype=float)
            day=stamp.normalize()
        rows=store.read_profiles(start,end)
        if rows is None or [r[0] for r in rows]!=list(range(start,end)):
            return None
        base=profile(rows)
        if base is None:
            return None
        levels={}
        for row in rows:
            for k,pair in row[7].items():
                v=levels.setdefault(int(k),[0.,0.])
                v[0]+=pair[0]
                v[1]+=pair[1]
        extra,session=footprint(levels,session,base["low"],base["high"])
        records.append({**base,**extra})
        stamps.append(stamp)
        previous=end
    if len(records)<21:
        return None
    return rolling_features(pd.DataFrame(records,index=pd.DatetimeIndex(stamps)))
