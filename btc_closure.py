"""UTC period aggregation from complete daily BTC spot bars."""
import pandas as pd
FRAMES=("1D","1W","1M","3M","6M","12M","1Y")
def closed_periods(d, frame, as_of):
    if frame not in FRAMES: raise ValueError("Unknown timeframe")
    now=pd.to_datetime(as_of,unit="s",utc=True)
    q=d.copy()
    q["date"]=pd.to_datetime(q.timestamp,unit="s",utc=True)
    q=q.sort_values("date")
    if q.date.duplicated().any() or not q.date.eq(q.date.dt.normalize()).all():
        raise ValueError("Duplicate or non-UTC daily bars")
    q=q[q.date+pd.Timedelta(days=1)<=now]
    rows=[]
    def emit(start,end):
        if end>now: return
        part=q[(q.date>=start)&(q.date<end)]
        if len(part)!=(end-start).days: return
        rows.append(dict(start=start,end=end,open=float(part.open.iloc[0]),high=float(part.high.max()),low=float(part.low.min()),close=float(part.close.iloc[-1]),volume=float(part.volume.sum())))
    if q.empty: return pd.DataFrame(rows)
    if frame=="12M":
        for end in pd.date_range(q.date.min().normalize().replace(day=1),now,freq="MS"):
            emit(end-pd.DateOffset(months=12),end)
    else:
        for date in q.date:
            if frame=="1D": start=date; end=start+pd.Timedelta(days=1)
            elif frame=="1W": start=date-pd.Timedelta(days=date.weekday()); end=start+pd.Timedelta(days=7)
            else:
                n={"1M":1,"3M":3,"6M":6,"1Y":12}[frame]
                start=date.replace(month=((date.month-1)//n)*n+1,day=1)
                end=start+pd.DateOffset(months=n)
            if not rows or rows[-1]["start"]!=start: emit(start,end)
    return pd.DataFrame(rows)
