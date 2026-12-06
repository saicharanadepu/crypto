"""Expanded BTC research: causal daily features and historical outcome tests."""
import numpy as np
import pandas as pd
import requests
import streamlit as st

def features(d):
    c=d.close; h=d.high; l=d.low; v=d.volume
    ma=c.rolling(200).mean(); delta=c.diff()
    up=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean()
    dn=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    rsi=100-100/(1+up/dn.replace(0,np.nan))
    macd=c.ewm(span=12,adjust=False).mean()-c.ewm(span=26,adjust=False).mean()
    rv=v/v.shift(1).rolling(20).median()
    peak=h.cummax(); draw=1-c/peak
    support=l.shift(1).rolling(20).min(); resistance=h.shift(1).rolling(20).max()
    f=pd.DataFrame({"draw":draw,"mayer":c/ma,"rsi":rsi,"vol":c.pct_change().rolling(30).std(),"momentum":c.pct_change(90)})
    signals={}
    def add(name,bull,bear,valid):
        signals[name]=pd.Series(np.where(valid,np.where(bull,1,np.where(bear,-1,0)),np.nan),index=c.index)
    add("Mayer multiple",c/ma<.8,c/ma>2.4,ma.notna())
    add("200-day trend", (c>ma)&(ma>ma.shift(20)),(c<ma)&(ma<ma.shift(20)),ma.shift(20).notna())
    weekly=c.resample("W-SUN").last().rolling(200).mean().shift(1).reindex(c.index,method="ffill")
    add("200-week valuation",c<weekly,c>weekly*3,weekly.notna())
    add("Pi Cycle overheating",c<0,c.rolling(111).mean()>=2*c.rolling(350).mean(),c.rolling(350).mean().notna())
    add("RSI extremes",rsi<30,rsi>70,rsi.notna())
    add("MACD crossover",(macd>macd.ewm(span=9,adjust=False).mean())&(macd.shift(1)<=macd.ewm(span=9,adjust=False).mean().shift(1)),(macd<macd.ewm(span=9,adjust=False).mean())&(macd.shift(1)>=macd.ewm(span=9,adjust=False).mean().shift(1)),ma.notna())
    add("20-day structure breakout",c>resistance,c<support,support.notna())
    add("Liquidity sweep proxy",(l<support)&(c>support),(h>resistance)&(c<resistance),support.notna())
    add("Volume climax proxy",(rv>2)&(c>d.open),(rv>2)&(c<d.open),rv.notna())
    add("ATH drawdown valuation",draw>.65,draw<.05,ma.notna())
    add("90-day momentum",f.momentum>.15,f.momentum<-.15,f.momentum.notna())
    add("RSI divergence proxy",(c<c.shift(20))&(rsi>rsi.shift(20)+10),(c>c.shift(20))&(rsi<rsi.shift(20)-10),rsi.shift(20).notna())
    add("Wyckoff range proxy",(l<support)&(c>support)&(rv>1.5),(h>resistance)&(c<resistance)&(rv>1.5),rv.notna()&support.notna())
    return f,pd.DataFrame(signals)

def analogs(d,f):
    rows=[]; c=d.close
    for horizon in (30,90,180,365):
        sample=f.copy(); sample["outcome"]=c.shift(-horizon)/c-1
        # fixed nonoverlapping windows, only matured outcomes
        sample=sample.iloc[::horizon].dropna()
        now=f.iloc[-1]
        if now.isna().any(): continue
        scale=sample[f.columns].std().replace(0,np.nan)
        dist=((sample[f.columns]-now)/scale).pow(2).mean(axis=1).pow(.5)
        match=sample.loc[dist[dist<=1].sort_values().index]
        n=len(match); row={"Days":horizon,"Samples":n}
        if n>=10:
            q=match.outcome.quantile([.1,.5,.9])
            row.update({"P10 price":c.iloc[-1]*(1+q.loc[.1]),"Median price":c.iloc[-1]*(1+q.loc[.5]),"P90 price":c.iloc[-1]*(1+q.loc[.9]),"Rise >5%":(match.outcome>.05).mean(),"Fall >5%":(match.outcome<-.05).mean(),"Range":match.outcome.between(-.05,.05).mean()})
        rows.append(row)
    return pd.DataFrame(rows)

def reliability(d,s):
    rows=[]
    for name in s:
        for horizon in (30,90,180,365):
            ret=d.close.shift(-horizon)/d.close-1
            # chronological holdout; no overlapping events within a strategy/horizon
            start=int(len(d)*.7); last=-horizon; results=[]
            for i in range(start,len(d)-horizon):
                val=s[name].iloc[i]
                if pd.notna(val) and val!=0 and i-last>=horizon:
                    results.append(float(val*ret.iloc[i])); last=i
            n=len(results)
            rows.append({"Strategy":name,"Days":horizon,"Holdout signals":n,"Directional hit rate":np.mean(np.array(results)>0) if n>=10 else np.nan,"Mean signed return":np.mean(results) if n>=10 else np.nan})
    return pd.DataFrame(rows)

@st.cache_data(ttl=3600,show_spinner=False)
def network():
    metrics="CapMrktCurUSD,CapRealUSD,SplyCur,HashRate,DiffMean"
    r=requests.get("https://community-api.coinmetrics.io/v4/timeseries/asset-metrics",params={"assets":"btc","metrics":metrics,"frequency":"1d","page_size":100,"start_time":(pd.Timestamp.utcnow()-pd.Timedelta(days=90)).date().isoformat()},timeout=15)
    r.raise_for_status()
    x=pd.DataFrame(r.json()["data"])
    for m in metrics.split(","): x[m]=pd.to_numeric(x[m],errors="coerce")
    x["MVRV"]=x.CapMrktCurUSD/x.CapRealUSD
    x["Realized price"]=x.CapRealUSD/x.SplyCur
    return x

def render_super(d,cycle_table=None):
    st.markdown("""<style>.st-key-btc_workspace_view button{transition:background .2s,border-color .2s,box-shadow .2s;border-radius:7px!important}.st-key-btc_workspace_view button:hover{border-color:#67e8f9!important;color:#67e8f9!important}.st-key-btc_workspace_view button[aria-pressed="true"],.st-key-btc_workspace_view button[aria-checked="true"]{background:#12384b!important;color:#67e8f9!important;box-shadow:inset 0 -2px #67e8f9}</style>""",unsafe_allow_html=True)
    view=st.session_state.get('btc_workspace_view') or 'Overview'
    if view=='Performance':
        from btc_performance import render as render_performance
        render_performance()
        return
    if view=='Strategy lab':
        from btc_strategy_lab import render as render_strategies
        render_strategies()
        with st.expander('Existing backtesting and cycle research'):
            from btc_cycle_v3 import render as render_cycle_v3
            render_cycle_v3(d,cycle_table)
        return
    if view=='Overview':
        from btc_live_view import render as render_live
        render_live(d)
        return
    import plotly.graph_objects as go
    from btc_dashboard import render as render_dashboard
    f,s=features(d); a=f.iloc[-1]; price=float(d.close.iloc[-1])
    dates=pd.to_datetime(["2012-11-28","2016-07-09","2020-05-11","2024-04-20"])
    now=d.index[-1]; current=d.loc[dates[-1]:]
    if current.empty:
        st.warning("Current cycle history unavailable"); return
    peak_date=current.close.idxmax(); peak=float(current.close.max())
    draw=1-price/peak; age=(now-peak_date).days
    history=[]; overlay={}; peak_overlay={}
    for i,start in enumerate(dates):
        end=dates[i+1] if i+1<len(dates) else None
        w=d.loc[start:] if end is None else d[(d.index>=start)&(d.index<end)]
        if w.empty or w.index[0]!=start: continue
        p=w.close.idxmax(); b=w.loc[p:].close.idxmin()
        complete=end is not None and now>=end
        history.append({"Cycle":str(start.year),"Peak date":p,"Low date":b,"Peak":w.close.loc[p],"Low":w.close.loc[b],"Drawdown":1-w.close.loc[b]/w.close.loc[p],"Halving to peak":(p-start).days,"Peak to low":(b-p).days,"Complete":complete})
        overlay[str(start.year)]=pd.Series(w.close.to_numpy()/w.close.iloc[0],index=(w.index-start).days)
        after=w.loc[p:]; peak_overlay[str(start.year)]=pd.Series(after.close.to_numpy()/w.close.loc[p],index=(after.index-p).days)
    hist=pd.DataFrame(history); done=hist[hist.Complete] if len(hist) else hist
    phase="Below 200-day trend; recovery unconfirmed" if a.mayer<1 else "Above 200-day trend; macro reversal not established"
    if view=="Cycle outlook":
        st.caption("[Learn technical terms →](?page=Research+Desk)")
    import streamlit.components.v1 as components
    from html import escape
    elapsed=(now-dates[-1]).days
    window="Historical timing unavailable"
    timing="Insufficient completed cycles"
    progress=0
    if len(done):
        lo=int(done["Peak to low"].min()); hi=int(done["Peak to low"].max())
        window=f"{(peak_date+pd.Timedelta(days=lo)).date()} — {(peak_date+pd.Timedelta(days=hi)).date()}"
        timing=("Window passed" if age>hi else "Within historical window" if age>=lo else "Before historical window")+f" · {len(done)} completed cycles"
        progress=max(0,min(100,100*age/max(hi,1)))
    pct=max(0,min(100,100*draw))
    if view=='Cycle outlook':
        _flow_panel(f"""<style>
        *{{box-sizing:border-box}}body{{margin:0;background:#0B1120;color:#F8FAFC;font:15px Segoe UI,Arial,sans-serif}}main{{padding:0}}h3{{margin:0;font-size:16px}}main>p{{margin:4px 0 10px;color:#D5DFEC;font-size:15px}}.grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}}.tile{{position:relative;overflow:hidden;border:1px solid var(--c);background:linear-gradient(135deg,#081b2b,#0b293d);border-radius:15px;padding:10px 12px;min-height:88px}}.tile:after{{content:"";position:absolute;inset:0;background:linear-gradient(110deg,transparent 30%,#ffffff12 50%,transparent 70%);animation:sweep 4s infinite;pointer-events:none}}strong{{display:block;color:var(--c);font-size:25px;margin:5px 0}}small{{color:#D5DFEC}}.window{{margin-top:8px;border:1px solid #B5BDF9;border-radius:15px;background:linear-gradient(135deg,#081b2b,#0b293d);padding:10px 12px}}.track{{height:6px;background:#334155;border-radius:8px;margin:6px 0;overflow:hidden}}.fill{{height:100%;background:linear-gradient(90deg,#60A5FA,#B5BDF9,#34d399);background-size:200% 100%;animation:flow 3s infinite linear}}.ring{{width:46px;height:46px;float:right}}.arc{{animation:reveal 1.3s ease-out}}@keyframes reveal{{from{{stroke-dasharray:0 100}}}}@keyframes sweep{{0%{{transform:translateX(-100%)}}70%,100%{{transform:translateX(100%)}}}}@keyframes flow{{to{{background-position:200% 0}}}}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}@media(max-width:550px){{.grid{{grid-template-columns:repeat(3,minmax(0,1fr))}}}}
        </style><main><h3>BITCOIN CYCLE INTELLIGENCE</h3><p>{escape(phase)}</p><div class="grid"><div class="tile" style="--c:#60A5FA"><small>DAYS SINCE HALVING</small><strong>{elapsed:,}</strong><small>Since April 20, 2024</small></div><div class="tile" style="--c:#B5BDF9"><small>DAYS SINCE OBSERVED PEAK</small><strong>{age:,}</strong><small>{peak_date.date()}</small></div><div class="tile" style="--c:#fb7185"><small>CYCLE DRAWDOWN</small><svg class="ring" viewBox="0 0 60 60"><circle cx="30" cy="30" r="24" fill="none" stroke="#334155" stroke-width="6"/><circle class="arc" cx="30" cy="30" r="24" fill="none" stroke="#fb7185" stroke-width="6" pathLength="100" stroke-dasharray="{pct} 100" transform="rotate(-90 30 30)"/></svg><strong>{draw:.1%}</strong><small>Daily close relative to cycle peak</small></div></div><div class="window"><small>HISTORICAL BOTTOM TIMING REFERENCE</small><strong style="--c:#B5BDF9;font-size:19px">{escape(window)}</strong><div>{escape(timing)}</div><div class="track"><div class="fill" style="width:{progress}%"></div></div><small>Progress vs. longest historical peak-to-low interval; not bottom confirmation.</small></div></main>""")
    section={'Market & sentiment':'Market charts','Cycle outlook':'Cycle outlook','Strategy lab':'Strategy lab'}[view]
    if view=='Strategy lab':
        section='Backtesting'
    if section=="Market charts":
        render_dashboard(d,f,s)
        return
    if section=="Cycle outlook":
        with st.expander("Cross-market intelligence V4",expanded=False):
            if st.checkbox("Load cross-market research",key="cross_v4_load"):
                from btc_cross_v4 import render as render_cross
                render_cross(d)
        st.subheader("Compare historical cycles")
        mode=st.radio("Align chart by",["Halving","Cycle peak"],horizontal=True)
        fig=go.Figure()
        palette={"2012":"#60A5FA","2016":"#B5BDF9","2020":"#34d399","2024":"#fbbf24"}
        for name,v in (overlay if mode=="Halving" else peak_overlay).items():
            anchor=pd.Timestamp(name+"-01-01")
            if mode=="Halving": anchor=next(t for t in dates if str(t.year)==name)
            else: anchor=hist.loc[hist.Cycle.eq(name),"Peak date"].iloc[0]
            actual_dates=anchor+pd.to_timedelta(v.index,unit="D")
            actual=d.close.reindex(actual_dates).to_numpy()
            fig.add_scatter(x=v.index,y=v.values,name=name,line=dict(color=palette.get(name,"#B8C5D6"),width=3 if name=="2024" else 2),customdata=list(zip(actual_dates.strftime("%Y-%m-%d"),actual,100*(v.values-1))),hovertemplate="Cycle "+name+"<br>Date: %{customdata[0]}<br>Days: %{x}<br>BTC: $%{customdata[1]:,.0f}<br>Change from anchor: %{customdata[2]:+.1f}%<extra></extra>")
        fig.update_layout(template="plotly_dark",paper_bgcolor="#0B1120",plot_bgcolor="#101827",font=dict(color="#F8FAFC",size=15),title="Historical Bitcoin cycle comparison",yaxis_type="log",xaxis_title="Days from anchor",yaxis_title="Price multiple",height=480,margin=dict(l=60,r=24,t=75,b=60),legend=dict(orientation="h",y=1.02,x=0),hovermode="closest")
        fig.update_xaxes(gridcolor="#334155")
        fig.update_yaxes(gridcolor="#334155")
        fig.add_hline(y=1,line_dash="dot",line_color="#B8C5D6")
        st.plotly_chart(fig,use_container_width=True,theme=None)
        import streamlit.components.v1 as components
        tiles=[]
        for _,row in hist.iterrows():
            name=str(row["Cycle"])
            color=palette.get(name,"#B8C5D6")
            tiles.append(f'<article style="--c:{color}"><b>{name} CYCLE</b><small>{"Completed" if row["Complete"] else "Ongoing / provisional"}</small><strong>{row["Drawdown"]:.1%}</strong><small>Peak-to-low drawdown</small><hr><div>Peak: ${row["Peak"]:,.2f}</div><div>Low: ${row["Low"]:,.2f}</div><div>Peak date: {row["Peak date"].date()}</div><div>Low date: {row["Low date"].date()}</div><div>Halving to peak: {row["Halving to peak"]} days</div><div>Peak to low: {row["Peak to low"]} days</div></article>')
        components.html("""<style>body{margin:0;background:#0B1120;color:#F8FAFC;font:15px Segoe UI,Arial,sans-serif}main{padding:16px}.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}article{position:relative;overflow:hidden;background:linear-gradient(135deg,#081b2b,#0b293d);border:1px solid var(--c);border-radius:14px;padding:14px}article:after{content:"";position:absolute;inset:0;pointer-events:none;background:linear-gradient(110deg,transparent 35%,#ffffff12 50%,transparent 65%);animation:sweep 5s infinite}b,strong{color:var(--c)}strong{display:block;font-size:25px;margin-top:10px}small{display:block;color:#B8C5D6;margin:6px 0}hr{border:0;border-top:1px solid #334155}article div{margin:5px 0}@keyframes sweep{0%{transform:translateX(-100%)}70%,100%{transform:translateX(100%)}}@media(max-width:700px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(prefers-reduced-motion:reduce){*{animation:none!important}}</style><main><h3>HISTORICAL CYCLE STATISTICS</h3><div class="grid">"""+''.join(tiles)+'</div></main>',height=350,scrolling=True)
        with st.expander("Detailed historical cycle data"):
            from html import escape as esc_cycle
            rows=[]
            for _, row in hist.iterrows():
                values=[str(row["Cycle"]),str(pd.Timestamp(row["Peak date"]).date()),str(pd.Timestamp(row["Low date"]).date()),f'${row["Peak"]:,.2f}',f'${row["Low"]:,.2f}',f'{row["Drawdown"]:.1%}',f'{row["Halving to peak"]} days',f'{row["Peak to low"]} days']
                cells="".join(f"<td>{esc_cycle(v)}</td>" for v in values)
                complete=bool(row["Complete"])
                color="#34d399" if complete else "#fbbf24"
                rows.append(f'<tr>{cells}<td style="color:{color}">{"Completed" if complete else "Ongoing"}</td></tr>')
            components.html("""<style>body{margin:0;background:#0B1120;color:#F8FAFC;font:15px Segoe UI,Arial,sans-serif}main{padding:12px}.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}td,th{padding:12px 8px;white-space:nowrap;text-align:left;border-bottom:1px solid #334155}th{background:#243247;color:#D5DFEC}td{background:linear-gradient(135deg,#081b2b,#0b293d)}td:nth-child(6){color:#fb7185}tr:hover td{background:#334155}</style><main><div class="scroll"><table><thead><tr><th>Cycle</th><th>Peak date</th><th>Low date</th><th>Peak</th><th>Low</th><th>Drawdown</th><th>Halving to peak</th><th>Peak to low</th><th>Status</th></tr></thead><tbody>"""+''.join(rows)+'</tbody></table></div></main>',height=270,scrolling=False)
        st.markdown("""<div style="background:linear-gradient(135deg,#081b2b,#0b293d);color:#D5DFEC;border-left:4px solid #B5BDF9;border-radius:10px;padding:12px 16px;font-size:15px"><b style="color:#B5BDF9">RESEARCH METHODOLOGY</b><p style="margin:6px 0 0">Daily closes; incomplete cycle low is provisional. Peak alignment is retrospective.</p></div>""",unsafe_allow_html=True)
        with st.expander("How to read the cycle chart"):
            st.markdown("""<div style="background:linear-gradient(135deg,#081b2b,#0b293d);color:#F8FAFC;border-radius:12px;padding:16px"><div style="display:flex;flex-wrap:wrap;gap:24px"><span><b style="color:#B5BDF9">1.0x</b> Starting price</span><span><b style="color:#fb7185">0.4x</b> 60% decline</span><span><b style="color:#34d399">2.0x</b> 100% gain</span></div><p>Halving mode starts at the halving-day close; peak mode starts at the cycle peak close. Hover on a line for actual price and date. Similar paths do not guarantee similar outcomes.</p></div>""",unsafe_allow_html=True)
        st.subheader("Scenario Intelligence Center")
        levels=[.50,.60,.65,.70,.75,.80,.85]
        targets=[peak*(1-z) for z in levels]
        changes=[v/price-1 for v in targets]
        fig=go.Figure(go.Bar(x=[f"{z:.0%} drawdown" for z in levels],y=[100*v for v in changes],marker_color=["#34d399" if v>=0 else "#fb7185" for v in changes],text=[f"${v:,.0f} · {c:+.1%}" for v,c in zip(targets,changes)],textposition="outside",customdata=targets,hovertemplate="Scenario price: $%{customdata:,.2f}<br>Change: %{y:+.2f}%<extra></extra>"))
        fig.update_layout(template="plotly_dark",paper_bgcolor="#0B1120",plot_bgcolor="#101827",title="Conditional drawdown scenarios",height=390,yaxis_title="Change from latest daily close (%)",margin=dict(l=55,r=20,t=65,b=65),yaxis=dict(range=[min(-10,min(changes)*120),max(10,max(changes)*125)],gridcolor="#334155"))
        st.plotly_chart(fig,use_container_width=True,theme=None)
        st.caption("Conditional stress scenarios relative to observed cycle peak; not forecasts or support guarantees.")
        forecast=analogs(d,f)
        cards=[]
        for _,row in forecast.iterrows():
            n=int(row["Samples"]); days=int(row["Days"])
            if n<10 or pd.isna(row.get("Median price")):
                body=f'<strong style="color:#B8C5D6">Insufficient evidence</strong><small>{n} historical matches · minimum 10 required</small>'
            else:
                low,mid,high=(float(row[k]) for k in ("P10 price","Median price","P90 price"))
                parts=[float(row[k]) for k in ("Rise >5%","Range","Fall >5%")]
                colors=["#34d399","#fbbf24","#fb7185"]
                bar="".join(f'<i style="width:{v*100:.3f}%;background:{c}"></i>' for v,c in zip(parts,colors))
                body=f'<div class="v8-orbit" aria-hidden="true">◉</div><strong>${mid:,.0f}</strong><small>Historical median implied price</small><div class="range">P10 ${low:,.0f} — P90 ${high:,.0f}</div><div class="bar">{bar}</div><small>Rise {parts[0]:.1%} · Range {parts[1]:.1%} · Fall {parts[2]:.1%}</small><small>{n} historical matches</small>'
            cards.append(f'<article><b>{days}-DAY HORIZON</b>{body}</article>')
        support=float(d.low.shift(1).rolling(20).min().iloc[-1]); resistance=float(d.high.shift(1).rolling(20).max().iloc[-1])
        import streamlit.components.v1 as components
        _flow_panel("""<style>body{margin:0;background:#0B1120;color:#F8FAFC;font:15px Segoe UI,Arial,sans-serif}main{padding:16px}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}article{border:1px solid #38bdf8;border-radius:14px;padding:16px;background:linear-gradient(135deg,#081b2b,#0b293d);position:relative;overflow:hidden}article:after{content:"";position:absolute;inset:0;pointer-events:none;background:linear-gradient(110deg,transparent 35%,#ffffff12 50%,transparent 65%);animation:sweep 5s infinite}b{color:#B5BDF9}strong{display:block;font-size:22px;color:#60A5FA;margin:12px 0}small{display:block;color:#D5DFEC;margin:7px 0}.bar{display:flex;height:9px;border-radius:8px;overflow:hidden;margin:12px 0}.bar i{height:100%;animation:reveal 1s ease-out}.v8-orbit{float:right;width:48px;height:48px;border:1px solid #38bdf8;border-radius:50%;display:grid;place-items:center;color:#67e8f9;background:conic-gradient(transparent 65%,#22d3ee55);animation:v8orbit 6s linear infinite}@keyframes v8orbit{to{transform:rotate(360deg)}}.range{margin-top:12px}.conditions{margin-top:14px;display:grid;gap:8px}.conditions div{background:linear-gradient(135deg,#081b2b,#0b293d);border-left:4px solid var(--c);padding:12px;border-radius:8px}@keyframes reveal{from{opacity:.2}}@keyframes sweep{0%{transform:translateX(-100%)}70%,100%{transform:translateX(100%)}}@media(prefers-reduced-motion:reduce){*{animation:none!important}}</style><main><h3>HISTORICAL OUTCOME RANGES</h3><div class="grid">"""+''.join(cards)+f'</div><p>Historical frequencies, not calibrated probabilities. Rise/fall thresholds are ±5%.</p><div class="conditions"><div style="--c:#34d399"><b>RECOVERY</b> · Sustained reclaim of long-term trend and resistance (${resistance:,.0f})</div><div style="--c:#fb7185"><b>DOWNSIDE</b> · Renewed breakdown below prior 20-day support (${support:,.0f})</div><div style="--c:#fbbf24"><b>RANGE</b> · Neither condition persists</div></div></main>')
        from html import escape
        stress_rows=[]
        for z,v,c in zip(levels,targets,changes):
            color="#34d399" if c>=0 else "#fb7185"
            stress_rows.append(f'<tr><td>{z:.0%}</td><td>${v:,.2f}</td><td style="color:{color}">{c:+.2%}</td></tr>')
        analog_rows=[]
        for _,row in forecast.iterrows():
            cells=[]
            for key in ("P10 price","Median price","P90 price","Rise >5%","Fall >5%","Range"):
                value=row.get(key)
                if int(row["Samples"])<10 or pd.isna(value):
                    cells.append('<td class="muted">—</td>')
                else:
                    color={"Rise >5%":"#34d399","Fall >5%":"#fb7185","Range":"#fbbf24"}.get(key,"#F8FAFC")
                    formatted=f"${value:,.2f}" if "price" in key else f"{value:.2%}"
                    cells.append(f'<td style="color:{color}">{formatted}</td>')
            analog_rows.append(f'<tr><td>{int(row["Days"])}</td><td>{int(row["Samples"])}</td>'+''.join(cells)+'</tr>')
        with st.expander("Detailed scenario & historical analog data"):
            components.html("""<style>body{margin:0;background:#0B1120;color:#F8FAFC;font:15px Segoe UI,Arial,sans-serif}details{padding:16px;border:1px solid #38bdf8;border-radius:14px;background:linear-gradient(135deg,#081b2b,#0b293d)}summary{cursor:pointer;color:#B5BDF9;font-weight:600}h4{margin:18px 0 8px}.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}th,td{padding:10px;text-align:right;white-space:nowrap;border-bottom:1px solid #334155}th{background:#243247;color:#D5DFEC;font-size:13px}th:first-child,td:first-child{text-align:left}tr:hover td{background:#334155}.muted,small{color:#B8C5D6}</style><div style="padding:12px"><h4>Conditional stress scenarios</h4><div class="scroll"><table><thead><tr><th>Peak drawdown</th><th>Scenario price</th><th>Change from latest</th></tr></thead><tbody>"""+''.join(stress_rows)+'</tbody></table></div><h4>Historical analog outcomes</h4><div class="scroll"><table><thead><tr><th>Days</th><th>Samples</th><th>P10</th><th>Median</th><th>P90</th><th>Rise &gt;5%</th><th>Fall &gt;5%</th><th>Range</th></tr></thead><tbody>'+''.join(analog_rows)+'</tbody></table></div><p><small>— Insufficient evidence: fewer than ten historical matches or unavailable data. Historical frequencies are not calibrated probabilities.</small></p></div>',height=650,scrolling=False)
        st.markdown("[Wells Fargo cycle research](https://www.wellsfargoadvisors.com/research-analysis/reports/digital-assets/bitcoin-halving-cycle.htm) · [Glassnode halving comparison](https://studio.glassnode.com/charts/197cb424-ca19-4fc4-65d7-e4eec0ef7665) · [Galaxy cycle research](https://www.galaxy.com/insights/research/bitcoin-four-year-cycle-where-is-the-bottom)")
    else:
        from btc_cycle_v3 import render as render_cycle_v3
        render_cycle_v3(d,cycle_table)
        with st.expander("Historical recovery benchmarks"):
            from btc_recovery import render as render_recovery
            render_recovery(d)
        with st.expander("Technical reliability"):
            st.dataframe(reliability(d,s),hide_index=True)


def render_glossary():
    st.header("Technical glossary")
    glossary={"Halving":"Bitcoin mining reward is cut in half roughly every four years; new supply slows, but price is not guaranteed to rise.","Cycle peak":"Highest observed daily close in a cycle; may be exceeded later.","Drawdown":"Percentage decline from a previous high.","Support / resistance":"Areas where price previously found buying / selling pressure; either can break.","MVRV":"Market value divided by realized value, an on-chain cost-basis proxy. Below 1 suggests aggregate unrealized losses.","MVRV Z-score":"Market cap minus realized cap, scaled by historical market-cap volatility. Extreme values are valuation context.","NUPL":"Estimated net unrealized profit or loss as a share of market value.","CHoCH / BOS":"Change of character / break of structure: potential trend shift / continuation; current engine uses proxies.","FVG / OB":"Fair value gap / order block: price imbalance / candidate origin zone; neither guarantees support.","ATR / RVOL":"Average true range measures volatility; relative volume compares current volume with typical volume.","CAGR / Sharpe":"Annualized compound growth / risk-adjusted return; historical results are not promises.","Historical analog":"A previous period with similar measured conditions; not a prediction."}
    for term,meaning in glossary.items():
        st.markdown(f"**{term}:** {meaning}")


def _flow_panel(markup):
    """Render static dashboard HTML in normal page flow, with isolated CSS."""
    import streamlit as st
    css, body = markup.split("</style>", 1)
    css = css.split("<style>", 1)[1].replace("body{", ":scope{")
    st.html('<style>@scope (.cherry-flow-panel) {' + css + '}</style><div class="cherry-flow-panel">' + body + '</div>')
