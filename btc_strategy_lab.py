"""Research candidates, not validated trading signals."""
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from btc_reversal import candles, detect

NAMES=["Trendline","Fibonacci","Volume profile proxy","Pitchfork","Gann Box & Fan","Classical patterns","Triangle compression","Elliott Wave","Daily range","SMC liquidity"]

@st.cache_data(max_entries=32,show_spinner=False)
def analyze(d):
    d=d.reset_index(drop=True)
    c=float(d.close.iloc[-1]); prev=float(d.close.iloc[-2])
    atr=float(pd.concat([d.high-d.low,(d.high-d.close.shift()).abs(),(d.low-d.close.shift()).abs()],axis=1).max(axis=1).tail(14).mean())
    out={}
    def add(name,levels,side=0,reason="",lines=None):
        out[name]={"levels":levels,"side":side,"reason":reason,"lines":lines or []}
        if side and atr>0:
            stop=c-side*atr*1.5
            out[name].update(entry=c,stop=stop,target=c+side*atr*3)
    h=d.high.to_numpy(); l=d.low.to_numpy()
    piv=[]
    for i in range(3,len(d)-4):
        if h[i]>max(h[i-3:i]) and h[i]>max(h[i+1:i+4]): piv.append((i,h[i],1))
        elif l[i]<min(l[i-3:i]) and l[i]<min(l[i+1:i+4]): piv.append((i,l[i],-1))
    highs=[p for p in piv if p[2]==1]; lows=[p for p in piv if p[2]==-1]
    if len(highs)>=2 and len(lows)>=2:
        def project(p):
            a,b=p[-2:]; slope=(b[1]-a[1])/(b[0]-a[0])
            return b[1]+slope*(len(d)-1-b[0]),slope,[(a[0],a[1]),(len(d)-1,b[1]+slope*(len(d)-1-b[0]))]
        top,ts,tl=project(highs); bot,bs,bl=project(lows)
        side=1 if prev<=top-ts and c>top else -1 if prev>=bot-bs and c<bot else 0
        add("Trendline",{},side,"Close crossing projected confirmed pivots; breakout candidate, not retest confirmation",[tl,bl])
        vol=float(d.volume.iloc[-1]/max(d.volume.iloc[-21:-1].mean(),1e-12))
        add("Triangle compression",{},side if ts<0<bs and top>bot and vol>=1.2 else 0,"Converging pivot lines; breakout RVOL >= 1.2",[tl,bl])
    # Confirmed alternating pivots, collapsing consecutive same-side extremes.
    swings=[]
    for p in piv:
        if swings and p[2]==swings[-1][2]:
            if p[2]*p[1]>p[2]*swings[-1][1]: swings[-1]=p
        else: swings.append(p)
    # Major swing: confirmed alternating pivots, minimum displacement and duration.
    major=[]
    for p in swings:
        if not major: major.append(p); continue
        q=major[-1]
        if p[2]==q[2]:
            if p[2]*(p[1]-q[1])>0: major[-1]=p
        elif p[0]-q[0]>=5 and abs(p[1]-q[1])>=max(2.5*atr,abs(q[1])*.01):
            major.append(p)
    if len(major)>=2:
        a,b=major[-2:]
        delta=b[1]-a[1]; direction=1 if delta>0 else -1
        fib={str(k):float(b[1]-delta*k) for k in (0,.236,.382,.5,.618,.65,.786,1)}
        zone=sorted([fib["0.618"],fib["0.65"]])
        after=d.iloc[b[0]+1:]
        invalid=bool((after.low<a[1]).any() or (after.high>b[1]).any()) if direction==1 else bool((after.high>a[1]).any() or (after.low<b[1]).any())
        touched=l[-1]<=zone[1] and h[-1]>=zone[0]
        side=direction if not invalid and touched and (c>zone[1] and c>prev if direction==1 else c<zone[0] and c<prev) else 0
        add("Fibonacci",fib,side,("Invalidated or extended swing" if invalid else "Major swing golden-zone rejection · "+("bullish" if direction==1 else "bearish")), [[(a[0],a[1]),(b[0],b[1])]])
        f=out["Fibonacci"]; f["anchors"]=(a,b); f["invalid"]=invalid
        if side:
            stop=float(a[1]-direction*.25*atr); target=float(b[1]+delta*.272)
            risk=direction*(c-stop)
            if risk>0 and direction*(target-c)>=2*risk:
                f.update(entry=c,stop=stop,target=target)
            else:
                f["side"]=0; f["reason"]+=" · reward/risk below 2R"
                for key in ("entry","stop","target"): f.pop(key,None)
    else:
        add("Fibonacci",{},0,"No qualifying confirmed major swing")
    n=len(d)-1
    def reject(level):
        return 1 if prev>=level and l[-1]<=level<c and c>prev else -1 if prev<=level and h[-1]>=level>c and c<prev else 0
    def cross(level):
        return 1 if prev<=level<c else -1 if prev>=level>c else 0
    hist=d.iloc[-121:-1]
    bins=np.linspace(hist.low.min(),hist.high.max(),25)
    if bins[-1]>bins[0]:
        weights,_=np.histogram((hist.high+hist.low+hist.close)/3,bins=bins,weights=hist.volume)
        k=int(weights.argmax()); left=right=k
        while weights[left:right+1].sum()<.7*weights.sum() and (left>0 or right<len(weights)-1):
            if right==len(weights)-1 or (left>0 and weights[left-1]>=weights[right+1]): left-=1
            else: right+=1
        poc=float((bins[k]+bins[k+1])/2); val=float(bins[left]); vah=float(bins[right+1])
        add("Volume profile proxy",{"POC":poc,"VAL":val,"VAH":vah},reject(val) if reject(val)==1 else -1 if reject(vah)==-1 else 0,"Approximate 70% candle-volume value area; boundary rejection")
    if len(swings)>=3:
        A,B,C=swings[-3:]
        midx=(B[0]+C[0])/2; midy=(B[1]+C[1])/2
        slope=(midy-A[1])/(midx-A[0])
        median=A[1]+slope*(n-A[0])
        offsets=[B[1]-(A[1]+slope*(B[0]-A[0])),C[1]-(A[1]+slope*(C[0]-A[0]))]
        lower=median+min(offsets); upper=median+max(offsets)
        lines=[[(A[0],A[1]),(n,median)],[(B[0],B[1]),(n,median+offsets[0])],[(C[0],C[1]),(n,median+offsets[1])]]
        add("Pitchfork",{},1 if slope>0 and reject(lower)==1 else -1 if slope<0 and reject(upper)==-1 else 0,"Andrews three-pivot median and parallel boundary rejection",lines)
        A,B=swings[-2:]; unit=abs(B[1]-A[1])/max(1,B[0]-A[0])
        lines=[[(A[0],A[1]),(n,A[1]+B[2]*unit*k*(n-A[0]))] for k in (.5,1,2)]
        levels={f"Box {k:g}":A[1]+(B[1]-A[1])*k for k in (.25,.5,.75,1)}
        add("Gann Box & Fan",levels,reject(levels["Box 0.5"]),"Swing-calibrated price per bar fan; not screen-angle Gann",lines)
        A,B,C=swings[-3:]
        side=0; label="No confirmed classical pattern"
        if abs(A[1]-C[1])<=max(atr,abs(A[1])*.005):
            side=cross(B[1])
            if side!=-A[2]: side=0
            label="Double bottom" if A[2]==-1 else "Double top"
        pattern=[(p[0],p[1]) for p in (A,B,C)]
        neck=B[1]
        if len(swings)>=5:
            P,Q,R,S,T=swings[-5:]
            if P[2]==R[2]==T[2] and R[2]*(R[1]-max(P[1],T[1]) if R[2]==1 else R[1]-min(P[1],T[1]))>atr and abs(P[1]-T[1])<=2*atr:
                ns=(S[1]-Q[1])/(S[0]-Q[0]); neck=S[1]+ns*(n-S[0])
                side=-R[2] if (-R[2])*(c-neck)>0 and (-R[2])*(prev-(neck-ns))<=0 else 0
                label="Head and shoulders" if R[2]==1 else "Inverse head and shoulders"
                pattern=[(p[0],p[1]) for p in (P,Q,R,S,T)]
        add("Classical patterns",{"Neckline":neck} if label!="No confirmed classical pattern" else {},side,label+"; neckline close crossing",[pattern] if label!="No confirmed classical pattern" else [])
    if len(swings)>=6:
        w=swings[-6:]; sign=w[1][2]; p=[sign*x[1] for x in w]
        valid=p[2]>p[0] and p[3]>p[1] and p[4]>p[1] and p[5]>p[3] and (p[3]-p[2])>=min(p[1]-p[0],p[5]-p[4])
        add("Elliott Wave",{"Wave 4 invalidation":w[4][1]} if valid else {},-sign if valid and cross(w[4][1])==-sign else 0,"Rule-based five-wave candidate; reversal only on wave 4 break" if valid else "No valid five-wave candidate", [[(x[0],x[1]) for x in w]] if valid else [])
    dates=pd.to_datetime(d.timestamp,unit="s",utc=True)
    day=dates.iloc[-1].normalize()
    prior=d.loc[(dates>=day-pd.Timedelta(days=1)) & (dates<day)]
    if len(prior) and (dates.diff().median()<=pd.Timedelta(days=1)):
        hi=float(prior.high.max()); lo=float(prior.low.min())
        add("Daily range",{"Previous UTC day high":hi,"Previous UTC day low":lo},cross(hi) if cross(hi)==1 else -1 if cross(lo)==-1 else 0,"Previous UTC day range breakout")
    for name in NAMES:
        if name not in out: add(name,{},0,"Insufficient structure for setup")
    add("SMC liquidity",{},0,"Monitoring liquidity sweep, CHoCH, BOS and retest")
    for direction in (1,-1):
        x=detect(d,direction)
        if x.get("Stage")!="WAIT":
            out["SMC liquidity"]["reason"] += " · "+x["Direction"]+" "+x["Stage"]
            if "Sweep price" in x: out["SMC liquidity"]["levels"][x["Direction"]+" sweep"]=x["Sweep price"]
        if x.get("Stage")=="RETEST" and "Reference entry" in x:
            out["SMC liquidity"]={"levels":{},"side":direction,"reason":"Single-timeframe retest; not multi-timeframe confirmation","lines":[],"entry":x["Reference entry"],"stop":x["Stop"],"target":x["TP2"]}
            break
    return out

def render():
    from html import escape
    st.markdown("**Multi-Timeframe Swing & Strategy Intelligence**")
    steps={"1W":604800,"1D":86400,"4H":14400,"1H":3600,"15M":900,"5M":300,"1M":60}
    tf=st.segmented_control("Research timeframe",list(steps),default="1H",key="multi_strategy_tf") or "1H"
    st.html('<style>.st-key-multi_strategy_tf button[aria-pressed="true"],.st-key-multi_strategy_tf [data-selected="true"]{background:#12384b!important;color:#67e8f9!important;border:1px solid #67e8f9!important;box-shadow:0 0 8px #67e8f955}</style>')
    def load(t):
        try:
            if t=="1W":
                daily=candles(86400).copy()
                daily.index=pd.to_datetime(daily.timestamp,unit="s",utc=True)
                grouped=daily.resample("W-MON",label="left",closed="left")
                frame=grouped.agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"})
                frame=frame.loc[grouped.close.count()==7].dropna()
                frame=frame.loc[frame.index+pd.Timedelta(days=7)<=pd.Timestamp.now(tz="UTC")]
                frame["timestamp"]=frame.index.astype("int64")//10**9
                frame=frame.reset_index(drop=True)
                if len(frame)<50 or not frame.timestamp.diff().dropna().eq(604800).all():
                    raise ValueError("Insufficient contiguous completed weekly candles")
            else:
                frame=candles(steps[t])
            return frame,analyze(frame),None
        except Exception as exc:
            return None,None,str(exc)
    frames={}
    import time
    now=time.monotonic()
    cache=st.session_state.setdefault("strategy_frame_snapshot",{})
    def snapshot(t):
        hit=cache.get(t)
        # Closed candles cannot change before the next interval boundary.
        wall=time.time()
        step=steps[t]
        offset=345600 if t=="1W" else 0
        boundary=int((wall-offset)//step)*step+offset
        if hit and len(hit)==3 and hit[2]==boundary and now-hit[0]<(30 if hit[1][0] is None else step):
            return hit[1]
        result=load(t)
        cache[t]=(now,result,boundary)
        return result
    frames[tf]=snapshot(tf)
    for t in ("1W","1D","4H","1H"):
        if t==tf: continue
        hit=cache.get(t)
        if hit and len(hit)==3:
            step=steps[t]; offset=345600 if t=="1W" else 0
            boundary=int((time.time()-offset)//step)*step+offset
            if hit[2]==boundary and hit[1][0] is not None:
                frames[t]=hit[1]
    if st.button("Refresh swing context",key="strategy_context_refresh"):
        for t in ("1W","1D","4H","1H"):
            if t not in frames: frames[t]=snapshot(t)
    d,results,error=frames[tf]
    st.caption("Closed-candle BTCUSD research · agreement counts are not probabilities")
    rows=[]
    for t in dict.fromkeys(["1W","1D","4H","1H",tf]):
        if t not in frames:
            rows.append(f"<div><b>{t}</b><small>Refresh context to load</small></div>"); continue
        frame,rs,err=frames[t]
        if rs is None:
            rows.append(f"<div><b>{t}</b><small>Data unavailable</small></div>")
            continue
        long=sum(v["side"]==1 for v in rs.values()); short=sum(v["side"]==-1 for v in rs.values())
        rows.append(f'<div style="{"border-color:#67e8f9;background:#12384b" if t==tf else ""}"><b>{t}</b><small style="color:#34d399">LONG {long}</small><small style="color:#fb7185">SHORT {short}</small></div>')
    st.html("""<style>.swing-v10{display:flex;gap:6px;flex-wrap:wrap}.swing-v10>div{flex:1;background:#0b2030;border:1px solid #31516a;border-radius:8px;padding:8px}.swing-v10 small{display:block;margin-top:3px}.strategy-v10{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:6px}.strategy-v10 article{border:1px solid var(--accent);border-radius:8px;background:#0b2030;padding:8px;min-height:65px}.strategy-v10 i{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--accent);margin-right:5px}.strategy-v10 .candidate i{animation:strategyPulse 1.8s infinite}@keyframes strategyPulse{50%{box-shadow:0 0 10px var(--accent)}}.strategy-v10 small{display:block;color:#b4c8da;margin-top:5px}@media(max-width:800px){.strategy-v10{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(prefers-reduced-motion:reduce){.strategy-v10 i{animation:none!important}}</style><div class="swing-v10">"""+''.join(rows)+'</div>')
    if results is None:
        st.warning("Selected timeframe unavailable: "+error)
        st.info("Other timeframe results remain available above. Select another timeframe to inspect its strategies.")
        return
    long=sum(v["side"]==1 for v in results.values());short=sum(v["side"]==-1 for v in results.values())
    available=sum(not v["reason"].startswith("Not implemented") for v in results.values())
    st.caption(f"{tf}: {long} bullish / {short} bearish candidates · {available}/10 engines available (includes context-only engines)")
    combine=st.toggle("Combine strategies",key="strategy_combine")
    if st.session_state.get("multi_strategy_name") not in NAMES:
        st.session_state["multi_strategy_name"]=NAMES[0]
    if "strategy_enabled" not in st.session_state:
        st.session_state["strategy_enabled"]=[st.session_state["multi_strategy_name"]]
    def choose(engine):
        st.session_state["multi_strategy_name"]=engine
        if combine:
            selected=list(st.session_state["strategy_enabled"])
            if engine in selected: selected.remove(engine)
            else: selected.append(engine)
            st.session_state["strategy_enabled"]=selected
        else: st.session_state["strategy_enabled"]=[engine]
    for start in range(0,len(NAMES),5):
        for col,engine in zip(st.columns(5),NAMES[start:start+5]):
            v=results[engine]
            status="BUY candidate" if v["side"]==1 else "SELL candidate" if v["side"]==-1 else "WAIT"
            selected=engine in st.session_state["strategy_enabled"] if combine else st.session_state["multi_strategy_name"]==engine
            with col:
                st.button(engine+" · "+status,key="strategy_card_"+str(NAMES.index(engine)),type="primary" if selected else "secondary",use_container_width=True,on_click=choose,args=(engine,))
    selected=[e for e in NAMES if e in st.session_state["strategy_enabled"]] if combine else [st.session_state["multi_strategy_name"]]
    if not selected:
        st.info("Select at least one strategy."); return
    name=st.session_state["multi_strategy_name"]
    if name not in selected: name=selected[0]
    if combine:
        buys=sum(results[e]["side"]==1 for e in selected)
        sells=sum(results[e]["side"]==-1 for e in selected)
        st.caption(f"Selected strategies: {len(selected)} · BUY {buys} · SELL {sells} · WAIT {len(selected)-buys-sells}. Agreement is not independent confirmation.")
    r=results[name]
    st.write(name+" · "+r["reason"])
    if combine: st.caption("Trade levels below belong to the focused strategy only; combined entries are not yet validated.")
    side=r["side"]
    valid=bool(side and all(np.isfinite(r.get(k,np.nan)) for k in ("entry","stop","target")))
    if valid:
        valid=side*(r["entry"]-r["stop"])>0 and side*(r["target"]-r["entry"])>0
    with st.container(border=True):
        cols=st.columns(5)
        cols[0].metric("Research signal",("BUY" if side==1 else "SELL") if valid else "WAIT")
        for col,key,label in zip(cols[1:4],["entry","stop","target"],["Entry","Stop loss","Take profit"]):
            col.metric(label,f"${r[key]:,.2f}" if valid else "—")
        cols[4].metric("Reward / risk",f'{abs(r["target"]-r["entry"])/abs(r["entry"]-r["stop"]):.2f}R' if valid else "—")
        st.caption("Unvalidated closed-candle research candidate; generic ATR risk levels except SMC. No execution.")
    dates=pd.to_datetime(d.timestamp,unit="s",utc=True)
    visible=d.tail(150)
    lo=float(visible.low.min()); hi=float(visible.high.max()); pad=max((hi-lo)*.12,hi*.001)
    left=dates.iloc[max(0,len(d)-150)]; right=dates.iloc[-1]
    fig=go.Figure(go.Candlestick(x=dates.tail(250),open=d.open.tail(250),high=d.high.tail(250),low=d.low.tail(250),close=d.close.tail(250),name="BTCUSD",increasing_line_color="#089981",decreasing_line_color="#f23645"))
    if name=="Fibonacci" and "anchors" in r:
        a,b=r["anchors"]
        start=dates.iloc[a[0]]
        for label,value in r["levels"].items():
            fig.add_shape(type="line",x0=start,x1=right,y0=value,y1=value,line=dict(color="#b45309" if label in ("0.618","0.65") else "#64748b",width=1))
            fig.add_annotation(x=right,y=value,text=f"{label} · {value:,.0f}",showarrow=False,xanchor="right",font=dict(color="#334155",size=10),bgcolor="#ffffff")
        z=sorted([r["levels"]["0.618"],r["levels"]["0.65"]])
        fig.add_shape(type="rect",x0=dates.iloc[b[0]],x1=right,y0=z[0],y1=z[1],fillcolor="#f59e0b",opacity=.15,line_width=0,layer="below")
    else:
        for label,value in r["levels"].items(): fig.add_hline(y=value,annotation_text=label)
    if name in ("Trendline","Triangle compression"):
        colors={"1W":"#c084fc","1D":"#60a5fa","4H":"#fbbf24","1H":"#34d399","15M":"#22d3ee","5M":"#f472b6","1M":"#94a3b8"}
        st.caption("Top-down trendline overlays")
        enabled=[]
        for col,t in zip(st.columns(7),steps):
            with col:
                with st.container(key="overlay_"+tf+"_"+t):
                    active=st.toggle(t,value=t==tf or t in frames,key="overlay_toggle_"+tf+"_"+t)
                    if active: enabled.append(t)
                    color=colors[t]
                    st.html(f'<style>.st-key-overlay_{tf}_{t} {{border:1px solid {color if active else "#394657"};border-radius:7px;padding:4px 8px;background:{color+"22" if active else "#151e2a"}}} .st-key-overlay_{tf}_{t} label p {{color:{color if active else "#94a3b8"}!important;font-weight:700}}</style>')
        for t in enabled:
            if t not in frames: frames[t]=snapshot(t)
        show_broken=st.checkbox("Show broken historical trendlines",value=True,key="strategy_broken_"+tf)
        for t in enabled:
            source,rs,err=frames[t]
            if source is None: continue
            source=source.reset_index(drop=True)
            times=pd.to_datetime(source.timestamp,unit="s",utc=True)
            for field,kind in (("high","Resistance"),("low","Support")):
                values=source[field].to_numpy()
                piv=[i for i in range(3,len(values)-3) if (values[i]>max(values[i-3:i]) and values[i]>max(values[i+1:i+4])) if field=="high"] if field=="high" else [i for i in range(3,len(values)-3) if values[i]<min(values[i-3:i]) and values[i]<min(values[i+1:i+4])]
                for a,b in list(zip(piv[:-1],piv[1:]))[-2:]:
                    slope=(values[b]-values[a])/(b-a)
                    end=len(values)-1
                    projected=values[b]+slope*(end-b)
                    closes=source.close.to_numpy()
                    broken=any((closes[j]>values[b]+slope*(j-b) if field=="high" else closes[j]<values[b]+slope*(j-b)) for j in range(b+4,end+1))
                    if broken and not show_broken: continue
                    start=times.iloc[a]
                    finish=right
                    if finish<=start: continue
                    start=max(start,left)
                    if start>=finish: continue
                    y0=values[a]+slope*((start-times.iloc[a]).total_seconds()/steps[t])
                    y1=values[a]+slope*((finish-times.iloc[a]).total_seconds()/steps[t])
                    if min(y0,y1)>hi+pad or max(y0,y1)<lo-pad: continue
                    fig.add_trace(go.Scatter(x=[start,finish],y=[y0,y1],mode="lines",name=f"{t} {kind}"+(" · broken" if broken else ""),line=dict(color=colors[t],dash="dot" if broken else "solid",width=2),opacity=.4 if broken else .9))
        fig.update_xaxes(range=[dates.iloc[max(0,len(d)-150)],dates.iloc[-1]])
    else:
        for line in r["lines"]: fig.add_trace(go.Scatter(x=[dates.iloc[i] for i,v in line],y=[v for i,v in line],mode="lines"))
    if combine:
        palette=["#2563eb","#b45309","#7c3aed","#089981","#be185d"]
        for j,e in enumerate(selected):
            if e==name: continue
            other=results[e]; color=palette[j%len(palette)]
            for label,value in other["levels"].items():
                if np.isfinite(value) and lo-pad<=value<=hi+pad:
                    fig.add_hline(y=value,line_color=color,line_dash="dot",annotation_text=e+" "+str(label),annotation_font_color=color,annotation_font_size=9)
            for line in other["lines"]:
                fig.add_trace(go.Scatter(x=[dates.iloc[i] for i,v in line],y=[v for i,v in line],mode="lines",name=e,line=dict(color=color,width=1.5)))
    if valid:
        for key,color in (("entry","#2563eb"),("stop","#dc2626"),("target","#059669")): fig.add_hline(y=r[key],annotation_text=key.upper(),annotation_font_color=color,line_color=color,line_dash="dot")
    fig.update_layout(template="plotly_white",paper_bgcolor="#ffffff",plot_bgcolor="#ffffff",font=dict(color="#263238"),margin=dict(l=12,r=65,t=20,b=35),height=480,xaxis_rangeslider_visible=False,showlegend=combine or name in ("Trendline","Triangle compression"),legend=dict(orientation="h",font=dict(color="#263238"),bgcolor="#ffffff"))
    fig.update_xaxes(range=[left,right],gridcolor="#e8edf2",tickfont=dict(color="#263238"),linecolor="#94a3b8",showticklabels=True)
    fig.update_yaxes(range=[lo-pad,hi+pad],side="right",gridcolor="#e8edf2",fixedrange=False,tickfont=dict(color="#263238"),linecolor="#94a3b8",showticklabels=True)
    fig.update_layout(uirevision=tf+name,dragmode="pan",hovermode="closest")
    st.plotly_chart(fig,use_container_width=True,theme=None,config={"scrollZoom":True,"displaylogo":False})
    st.caption("Backtesting, walk-forward validation and remaining engines pending.")
