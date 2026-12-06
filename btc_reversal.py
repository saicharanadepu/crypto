"""Closed-candle BTC reversal research; spot reference, no execution."""
import pandas as pd
import requests
import time
import streamlit as st

@st.cache_data(ttl=300,show_spinner=False)
def candles(step):
    now=int(time.time())
    r=requests.get("https://www.bitstamp.net/api/v2/ohlc/btcusd/",params={"step":step,"limit":500,"exclude_current_candle":"true"},timeout=12)
    r.raise_for_status()
    d=pd.DataFrame(r.json()["data"]["ohlc"]).astype(float).sort_values("timestamp").drop_duplicates("timestamp")
    d=d[d.timestamp+step<=now].reset_index(drop=True)
    if len(d)<100 or not d.timestamp.diff().dropna().eq(step).all() or now-d.timestamp.iloc[-1]>2*step: raise ValueError("Missing or stale candles")
    return d

def detect(d,side):
    # Transform bearish prices so the same causal rules apply in both directions.
    q=d.copy()
    if side==-1:
        q["high"]=-d.low; q["low"]=-d.high; q["close"]=-d.close; q["open"]=-d.open
    h,l,c,o=q.high,q.low,q.close,q.open
    atr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1).rolling(14).mean()
    rv=q.volume/q.volume.shift().rolling(20).median()
    state=None; events=[]
    for i in range(25,len(q)):
        if state and (i-state["start"]>80 or l.iloc[i]<state["extreme"]):
            state=None
        if state is None:
            floor=l.iloc[i-20:i].min()
            if l.iloc[i]<floor and c.iloc[i]>floor:
                state={"start":i,"swept":floor,"extreme":l.iloc[i],"level":h.iloc[i-10:i].max(),"stage":"SWEEP","events":[("Sweep",i)]}
            continue
        stage=state["stage"]
        if stage=="SWEEP" and c.iloc[i]>state["level"] and c.iloc[i]-o.iloc[i]>.7*atr.iloc[i]:
            state.update(stage="CHOCH",break_i=i,impulse=h.iloc[i],pullback=False)
            state["events"].append(("CHoCH proxy",i))
        elif stage=="CHOCH":
            if c.iloc[i]<o.iloc[i]: state["pullback"]=True
            if state["pullback"] and c.iloc[i]>state["impulse"] and c.iloc[i]-o.iloc[i]>.7*atr.iloc[i]:
                state.update(stage="BOS",bos_i=i,bos_level=state["impulse"])
                state["events"].append(("BOS proxy",i))
                if l.iloc[i]>h.iloc[i-2]:
                    state["fvg"]=(h.iloc[i-2],l.iloc[i])
                opposite=[j for j in range(max(state["break_i"],i-10),i) if c.iloc[j]<o.iloc[j]]
                if opposite:
                    j=opposite[-1]; state["ob"]=(l.iloc[j],h.iloc[j])
        elif stage=="BOS":
            zones=[state[k] for k in ("ob","fvg") if k in state]
            if zones and c.iloc[i]<min(z[0] for z in zones):
                state=None; continue
            if len(zones)==2 and all(l.iloc[i]<=z[1] and h.iloc[i]>=z[0] and c.iloc[i]>z[1] for z in zones) and c.iloc[i]>o.iloc[i] and rv.iloc[i]>=1.2:
                state.update(stage="RETEST",entry_i=i,entry=c.iloc[i],stop=state["extreme"]-.2*atr.iloc[i])
                state["events"].append(("OB + FVG rejection",i))
        elif stage=="RETEST":
            if i-state["entry_i"]>4 or l.iloc[i]<=state["stop"] or h.iloc[i]>=state["entry"]+2*(state["entry"]-state["stop"]): state=None
    if not state: return {"Direction":"Long" if side==1 else "Short","Stage":"WAIT"}
    out={"Direction":"Long" if side==1 else "Short","Stage":state["stage"],"Sweep price":side*state["extreme"],"Events":", ".join(x[0] for x in state["events"])}
    out["Swept level"]=side*state["swept"]
    out["Invalidation"]=side*state["extreme"]
    out["Sweep UTC"]=pd.to_datetime(q.timestamp.iloc[state["start"]],unit="s",utc=True)
    out["Last event UTC"]=pd.to_datetime(q.timestamp.iloc[state["events"][-1][1]],unit="s",utc=True)
    out["Age (candles)"]=len(q)-1-state["events"][-1][1]
    out["Latest RVOL"]=round(float(rv.iloc[-1]),2) if pd.notna(rv.iloc[-1]) else None
    if "break_i" in state: out["CHoCH level"]=side*state["level"]
    if "bos_level" in state: out["BOS level"]=side*state["bos_level"]
    for key in ("ob","fvg"):
        if key in state:
            lo,hi=sorted(side*x for x in state[key])
            out[key.upper()+" zone"]=f"{lo:,.2f} – {hi:,.2f}"
    if state["stage"]=="RETEST":
        out["Retest RVOL"]=round(float(rv.iloc[state["entry_i"]]),2)
        entry=state["entry"]; risk=entry-state["stop"]
        if risk>0:
            out.update({"Reference entry":side*entry,"Stop":side*state["stop"],"TP1":side*(entry+risk),"TP2":side*(entry+2*risk),"TP3":side*(entry+3*risk),"Signal UTC":str(pd.to_datetime(q.timestamp.iloc[state["entry_i"]],unit="s",utc=True))})
    return out

def render(daily):
    st.subheader("BTC Reversal & Entry Intelligence")
    st.caption("Bitstamp BTCUSD spot reference. Causal closed-candle structure proxies, not validated SMC or executable futures quotes.")
    try:
        frames={name:candles(step) for name,step in [("4H",14400),("1H",3600),("15M",900)]}
    except Exception as e:
        st.warning("Intraday data unavailable: "+str(e)); return
    latest_price = float(frames["15M"].close.iloc[-1])
    st.metric("Latest closed 15M BTCUSD", f"${latest_price:,.2f}")
    rows=[]
    for side in (1,-1):
        results={name:detect(frame,side) for name,frame in frames.items()}
        for name,r in results.items():
            rows.append({"Timeframe":name,**{k:v for k,v in r.items() if k not in ("Reference entry","Stop","TP1","TP2","TP3")}})
        a,b,c=[results[k] for k in ("4H","1H","15M")]
        bias=(daily.close.iloc[-1]>daily.close.rolling(20).mean().iloc[-1]) if side==1 else (daily.close.iloc[-1]<daily.close.rolling(20).mean().iloc[-1])
        ready=bias and a["Stage"] in ("BOS","RETEST") and b["Stage"] in ("BOS","RETEST") and c["Stage"]=="RETEST" and "Reference entry" in c
        st.write("**"+a["Direction"]+":** "+("Research candidate" if ready else "WAIT — confirmation incomplete"))
        if ready: st.json({k:v for k,v in c.items() if k in ("Reference entry","Stop","TP1","TP2","TP3","Signal UTC")})
    table=pd.DataFrame(rows)
    st.dataframe(table,hide_index=True,use_container_width=True)
    selected=st.selectbox("Inspect timeframe",list(frames),key="reversal_chart_frame")
    try:
        import plotly.graph_objects as go
        f=frames[selected].tail(160)
        dates=pd.to_datetime(f.timestamp,unit="s",utc=True)
        fig=go.Figure(go.Candlestick(x=dates,open=f.open,high=f.high,low=f.low,close=f.close,name="BTCUSD"))
        for row in rows:
            if row["Timeframe"]!=selected or row["Stage"]=="WAIT": continue
            color="#34d399" if row["Direction"]=="Long" else "#fb7185"
            for key in ("Sweep price","CHoCH level","BOS level"):
                if key in row: fig.add_hline(y=row[key],line_dash="dot",line_color=color,annotation_text=row["Direction"]+" "+key)
            fig.add_trace(go.Scatter(x=[row["Sweep UTC"]],y=[row["Sweep price"]],mode="markers",marker=dict(color=color,size=10),name=row["Direction"]+" sweep"))
        fig.update_layout(template="plotly_dark",height=440,xaxis_rangeslider_visible=False,margin=dict(l=10,r=10,t=15,b=10))
        st.plotly_chart(fig,use_container_width=True)
    except ImportError:
        st.caption("Interactive chart requires Plotly.")
    st.caption("Daily trend filter, 4H/1H structural alignment, 15M OB and FVG rejection with relative volume ≥1.2. Targets are gross 1R/2R/3R; fees, slippage and futures eligibility not verified. No orders.")
