"""Causal price-structure liquidity proxies, not actual liquidation orders."""
import math
def zones(bars, width=.005):
    if not 0<width<.1: raise ValueError("Invalid zone width")
    if len(bars)<5: return []
    h=list(bars.high); l=list(bars.low); price=float(bars.close.iloc[-1])
    if not math.isfinite(price) or price<=0: raise ValueError("Invalid close")
    result=[]
    for side,values in (("buy-side",h),("sell-side",l)):
        pivots=[]
        for i in range(2,len(values)-2):
            v=float(values[i]); neighbors=values[i-2:i]+values[i+1:i+3]
            if not math.isfinite(v) or v<=0: continue
            if side=="buy-side" and v>max(neighbors) and v>price and max(h[i+1:])<v: pivots.append(v)
            if side=="sell-side" and v<min(neighbors) and v<price and min(l[i+1:])>v: pivots.append(v)
        clusters=[]
        for v in sorted(pivots):
            if clusters and v<=clusters[-1][0]*(1+width): clusters[-1].append(v)
            else: clusters.append([v])
        for c in clusters:
            result.append(dict(side=side,low=min(c)*(1-width/2),high=max(c)*(1+width/2),level=sum(c)/len(c),touches=len(c),source="confirmed unswept pivot proxy",distance_pct=100*(sum(c)/len(c)/price-1)))
    return sorted(result,key=lambda x:(-x["touches"],abs(x["distance_pct"])))
