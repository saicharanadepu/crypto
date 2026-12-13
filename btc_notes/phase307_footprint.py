"""Footprint formulas ported from phase3062.aggregate; caller supplies complete session."""
import numpy as np
import pandas as pd

def footprint(levels, session, low, high):
    g = pd.DataFrame.from_dict(levels,orient="index",columns=["buy","sell"]).sort_index()
    if g.empty:
        raise ValueError("empty profile")
    g["volume"]=g.buy+g.sell
    idx=np.arange(g.index.min(),g.index.max()+10,10)
    h=g.reindex(idx,fill_value=0)
    up=(h.buy>=3*h.sell.shift(1)) & (h.sell.shift(1)>0) & (h.buy>0)
    dn=(h.sell>=3*h.buy.shift(-1)) & (h.buy.shift(-1)>0) & (h.sell>0)
    session=session.add(g.volume,fill_value=0).sort_index()
    grid=session.reindex(np.arange(session.index.min(),session.index.max()+10,10),fill_value=0)
    vals=grid.to_numpy(); center=int(np.argmax(vals)); lo=hi=center; total=vals[center]
    while total<.7*vals.sum() and (lo>0 or hi<len(vals)-1):
        left=vals[lo-1] if lo>0 else -1
        right=vals[hi+1] if hi<len(vals)-1 else -1
        if left>=right:
            lo-=1; total+=vals[lo]
        else:
            hi+=1; total+=vals[hi]
    nodes=grid[(grid>grid.shift(1))&(grid>grid.shift(-1))]
    valleys=grid[(grid<grid.shift(1))&(grid<grid.shift(-1))&(grid>0)]
    mid=(high+low)/2
    nearest=lambda a: float(min(a.index,key=lambda z:abs(z+5-mid))+5) if len(a) else np.nan
    return dict(stack_up=bool(up.rolling(3).sum().eq(3).any()),
        stack_down=bool(dn.rolling(3).sum().eq(3).any()),
        diagonal_up=int(up.sum()),diagonal_down=int(dn.sum()),
        session_poc=grid.index[center]+5,session_val=grid.index[lo],
        session_vah=grid.index[hi]+10,hvn=nearest(nodes),lvn=nearest(valleys)),session
