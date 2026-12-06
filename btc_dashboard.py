import time
import pandas as pd
import requests
import streamlit as st
import plotly.graph_objects as go

@st.cache_data(ttl=900,show_spinner=False)
def sentiment():
    r=requests.get("https://api.alternative.me/fng/",params={"limit":0,"format":"json"},timeout=12)
    r.raise_for_status()
    x=pd.DataFrame(r.json()["data"])
    x["value"]=pd.to_numeric(x.value,errors="raise")
    x["date"]=pd.to_datetime(pd.to_numeric(x.timestamp),unit="s",utc=True)
    if x.empty or not x.value.between(0,100).all(): raise ValueError("Invalid sentiment data")
    return x.sort_values("date").drop_duplicates("date")

def extreme_history(x,d):
    q=x.copy()
    q["day"]=q.date.dt.tz_convert("UTC").dt.tz_localize(None).dt.normalize()
    q["kind"]=q.value_classification.str.strip().str.lower()
    q["group"]=(q.kind.ne(q.kind.shift())|q.day.diff().ne(pd.Timedelta(days=1))).cumsum()
    prices=d.close.copy()
    prices.index=pd.to_datetime(prices.index,utc=True).tz_localize(None).normalize()
    rows=[]
    for _,g in q.groupby("group"):
        kind=g.kind.iloc[0]
        if kind not in ("extreme fear","extreme greed"): continue
        start,end=g.day.iloc[0],g.day.iloc[-1]
        extreme=g.loc[g.value.idxmin() if kind=="extreme fear" else g.value.idxmax()]
        active=end==q.day.iloc[-1]
        base=prices.get(start,float("nan"))
        row={"Sentiment":kind.title(),"Start":start.date(),"Last reading":end.date(),"Days":len(g),"Extreme score":int(extreme.value),"Extreme date":extreme.day.date(),"BTC at start":base,"BTC at extreme":prices.get(extreme.day,float("nan")),"Status":"Latest / ongoing as of feed" if active else "Ended or interrupted"}
        for h in (7,30,90,180):
            future=prices.get(start+pd.Timedelta(days=h),float("nan"))
            row[f"{h}D return %"]=100*(future/base-1) if pd.notna(base) and base>0 else float("nan")
        rows.append(row)
    st.subheader("Historical extreme fear & greed")
    st.caption("Provider classifications; consecutive calendar days grouped. Returns measured from the first day's BTC close, not a hindsight-selected extreme. Missing or immature returns remain blank. Same-day close is a descriptive reference, not a tested execution price.")
    if not rows:
        st.info("No extreme events in available history."); return
    table=pd.DataFrame(rows).sort_values("Start",ascending=False)
    from html import escape
    choice=st.segmented_control("Historical events",["Both","Extreme Fear","Extreme Greed"],default="Both",key="btc_extreme_widgets_filter") or "Both"
    view=table if choice=="Both" else table[table.Sentiment.eq(choice)]
    def episode_card(row):
        fear=row["Sentiment"]=="Extreme Fear"
        accent="#fb7185" if fear else "#34d399"
        def ret(h):
            v=row[f"{h}D return %"]
            color="#B8C5D6" if pd.isna(v) else "#34d399" if v>=0 else "#fb7185"
            label="Pending / unavailable" if pd.isna(v) else f"{v:+.2f}%"
            return f'<div><small>{h}D return</small><strong style="color:{color}">{label}</strong></div>'
        def usd(v): return "Unavailable" if pd.isna(v) else f"${v:,.2f}"
        return f'<article style="--accent:{accent}"><header><b>{escape(row["Sentiment"])}</b><small>{escape(row["Status"])}</small></header><div class="episode-main"><strong>{row["Extreme score"]}/100</strong><span>{row["Days"]} observed days</span></div><small>{row["Start"]} — {row["Last reading"]} · Extreme: {row["Extreme date"]}</small><div class="episode-prices"><span>BTC at start: {usd(row["BTC at start"])}</span><span>BTC at extreme: {usd(row["BTC at extreme"])}</span></div><div class="episode-returns">{"".join(ret(h) for h in (7,30,90,180))}</div></article>'
    latest_cards=pd.concat([view[view.Sentiment.eq(k)].head(1) for k in ("Extreme Fear","Extreme Greed")])
    st.html("""<style>.cherry-episodes{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;font-family:Segoe UI,Arial,sans-serif}.cherry-episodes article{background:linear-gradient(135deg,#081b2b,#0b293d);border:1px solid var(--accent);border-radius:12px;padding:12px;min-width:0;color:#F8FAFC}.cherry-episodes header,.episode-main,.episode-prices{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}.cherry-episodes header b{color:var(--accent);font-size:15px}.cherry-episodes small{font-size:13px;color:#D5DFEC}.episode-main strong{font-size:28px;color:var(--accent)}.episode-main span,.episode-prices{font-size:15px}.episode-prices{margin:8px 0}.episode-returns{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;border-top:1px solid #334155;padding-top:8px}.episode-returns strong,.episode-returns small{display:block;overflow-wrap:anywhere}.episode-returns strong{font-size:15px}@media(max-width:800px){.cherry-episodes{grid-template-columns:1fr}.episode-returns{grid-template-columns:repeat(2,minmax(0,1fr))}}</style><div class="cherry-episodes">"""+ "".join(episode_card(row) for _,row in latest_cards.iterrows())+"</div>")
    h=st.segmented_control("Return horizon",[7,30,90,180],default=30,format_func=lambda n:f"{n}D",key="episode_return_horizon") or 30
    with st.expander("Compare historical reactions",expanded=True):
        for col,metric in zip(st.columns(2),("Median return","Positive returns")):
            with col:
                fig=go.Figure()
                for kind,color in (("Extreme Fear","#fb7185"),("Extreme Greed","#34d399")):
                    v=table.loc[table["Sentiment"]==kind,f"{h}D return %"].dropna()
                    value=(v.median() if metric=="Median return" else 100*(v>0).mean()) if len(v) else None
                    fig.add_bar(x=[kind],y=[value],marker_color=color,text=[f"{value:.1f}%" if value is not None else ""],textposition="auto",customdata=[len(v)],hovertemplate="%{x}<br>%{y:.2f}%<br>Observations: %{customdata}<extra></extra>",showlegend=False)
                    if value is None: fig.add_annotation(x=kind,y=0,text="No data",showarrow=False,yshift=12)
                fig.update_layout(title=dict(text=f"{h}D {metric}",font=dict(size=14)),bargap=.45)
                fig.update_yaxes(ticksuffix="%",range=[0,100] if metric=="Positive returns" else None,zeroline=True)
                _dark_chart(fig,185,dict(l=42,r=10,t=32,b=30))
        st.caption("Historical frequencies only; return windows can overlap.")
    with st.expander("All historical episodes"):
        pages=max(1,(len(view)+7)//8)
        page=st.number_input("Page",min_value=1,max_value=pages,value=1,step=1,key="btc_episode_page_"+choice)
        subset=view.iloc[(page-1)*8:page*8]
        st.caption(f"{len(view)} episodes · Page {page} of {pages}")
        for col,(kind,color) in zip(st.columns(2),(("Extreme Fear","#fb7185"),("Extreme Greed","#34d399"))):
            with col:
                g=subset[subset["Sentiment"]==kind]
                fig=go.Figure()
                fig.add_bar(x=g["Start"].astype(str),y=g[f"{h}D return %"],marker_color=color,customdata=g[["Days","Extreme score","Last reading","BTC at start","BTC at extreme","Status"]].astype(str).values,hovertemplate="%{x}<br>Return: %{y:+.2f}%<br>Duration: %{customdata[0]} days<br>Extreme score: %{customdata[1]}<br>Last reading: %{customdata[2]}<br>BTC at start: %{customdata[3]}<br>BTC at extreme: %{customdata[4]}<br>%{customdata[5]}<extra></extra>")
                fig.update_layout(title=dict(text=f"{kind} · {h}D returns",font=dict(size=14)))
                fig.update_xaxes(type="category")
                fig.update_yaxes(ticksuffix="%",zeroline=True)
                if g.empty or not g[f"{h}D return %"].notna().any(): fig.add_annotation(x=.5,y=.5,xref="paper",yref="paper",text="No completed returns on this page",showarrow=False)
                _dark_chart(fig,205,dict(l=42,r=10,t=32,b=42))
        st.caption("Missing returns are omitted; duration and episode details are in hover and CSV.")
    st.download_button("Download sentiment events",table.to_csv(index=False),"btc_sentiment_events.csv","text/csv",key="btc_extreme_csv")

def render(d,f,s):
    from html import escape
    price=float(d.close.iloc[-1]); a=f.iloc[-1]
    change=d.close.pct_change().iloc[-1]
    metrics=[("BTC daily close",f"${price:,.0f}",f"{change:+.2%} daily change","#60A5FA"),("ATH drawdown",f"{a.draw:.1%}","From observed high","#fb7185"),("Daily RSI",f"{a.rsi:.1f}","Oversold" if a.rsi<30 else "Overbought" if a.rsi>70 else "Neutral range","#fbbf24"),("Mayer multiple",f"{a.mayer:.2f}x","Relative to 200-day MA","#B5BDF9")]
    cards="".join(f'<article style="--accent:{c}"><b>{escape(n)}</b><strong>{escape(v)}</strong><small>{escape(note)}</small></article>' for n,v,note,c in metrics)
    st.html("""<style>.cherry-research-metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}.cherry-research-metrics article{position:relative;overflow:hidden;background:linear-gradient(135deg,#081b2b,#0b293d);border:1px solid var(--accent);border-radius:12px;padding:12px;min-width:0}.cherry-research-metrics b,.cherry-research-metrics small{display:block;color:#D5DFEC;font-size:15px}.cherry-research-metrics strong{display:block;color:var(--accent);font-size:26px;margin:5px 0}.cherry-research-metrics article:after{content:"";position:absolute;inset:0;pointer-events:none;background:linear-gradient(110deg,transparent 35%,#ffffff0b 50%,transparent 65%);animation:researchSweep 5s infinite}@keyframes researchSweep{0%{transform:translateX(-100%)}70%,100%{transform:translateX(100%)}}@media(max-width:700px){.cherry-research-metrics{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(prefers-reduced-motion:reduce){.cherry-research-metrics article:after{animation:none}}</style><div class="cherry-research-metrics">"""+cards+"</div>")
    st.caption(f"Closed daily candle: {d.index[-1].date()} | Bitstamp")
    try:
        x=sentiment()
    except Exception:
        x=None
        st.warning("Fear & Greed unavailable")
    if x is not None:
        last=x.iloc[-1]; age=(pd.Timestamp.now(tz="UTC")-last.date).total_seconds()/3600
        if age>48: st.warning("Sentiment feed stale")
        delta=int(last.value-x.value.iloc[-2]) if len(x)>1 else None
        left,right=st.columns([1,2])
        with left:
            with st.container(border=True):
                st.markdown("**Market sentiment**")
                fig=go.Figure(go.Indicator(mode="gauge",value=last.value,gauge={"axis":{"range":[0,100]},"bar":{"color":"#F8FAFC","thickness":.22},"steps":[{"range":[0,25],"color":"#ef4444"},{"range":[25,45],"color":"#fb923c"},{"range":[45,55],"color":"#eab308"},{"range":[55,75],"color":"#84cc16"},{"range":[75,100],"color":"#22c55e"}]}))
                score=int(last.value)
                color="#fb7185" if score<45 else "#fbbf24" if score<55 else "#34d399"
                st.html(f'<div style="text-align:center;font-family:Segoe UI,Arial,sans-serif;line-height:1.25"><strong style="font-size:36px;color:{color}">{score}<span style="font-size:16px;color:#D5DFEC"> / 100</span></strong><div style="font-size:16px;font-weight:600;color:{color}">{escape(str(last.value_classification))}</div></div>')
                _dark_chart(fig,155,dict(l=28,r=28,t=12,b=18))
                if delta is not None: st.caption(f"{delta:+d} vs previous reading")
                st.caption("Extreme readings do not confirm a reversal.")
                st.caption("Alternative.me · "+str(last.date.date()))
        with right:
            with st.container(border=True):
                days=st.segmented_control("Sentiment history",[30,90,180,365],default=90,format_func=lambda n:f"{n}D",key="btc_sentiment_period") or 90
                fig=go.Figure(go.Scatter(x=x.date.tail(days),y=x.value.tail(days),name="Fear & Greed",fill="tozeroy",line=dict(color="#60A5FA",width=2),fillcolor="rgba(56,189,248,.18)"))
                fig.update_yaxes(range=[0,100]); fig.add_hline(y=25,line_dash="dot",line_color="#fb7185"); fig.add_hline(y=75,line_dash="dot",line_color="#34d399")
                _dark_chart(fig,245,dict(l=35,r=12,t=12,b=35))
    if x is not None:
        extreme_history(x,d)
    with st.expander("Learn: how to interpret Fear & Greed"):
        st.write("0–24: extreme fear; 25–44: fear; 45–54: mixed; 55–74: greed; 75–100: extreme greed (illustrative dashboard bands; provider classification may differ). Rising sentiment can accompany recovery or overheating. Falling sentiment can accompany a correction or capitulation. Extreme fear can persist for months; extreme greed can persist during a bull market. Compare sentiment with price structure and valuation before drawing conclusions.")
    st.markdown("[Sentiment source and methodology](https://alternative.me/crypto/fear-and-greed-index/)")
    period=st.selectbox("BTC chart period",[90,180,365,730],index=2,key="btc_dash_period")
    w=d.tail(period)
    fig=go.Figure(go.Candlestick(x=w.index,open=w.open,high=w.high,low=w.low,close=w.close,name="BTC"))
    for n in (50,200):
        fig.add_scatter(x=w.index,y=d.close.rolling(n).mean().reindex(w.index),name=f"{n}D MA")
    fig.update_layout(height=360,xaxis_rangeslider_visible=False,title="BTC price and trend")
    _dark_chart(fig,fig.layout.height or 300,dict(l=40,r=20,t=45,b=40))
    latest=s.iloc[-1]
    signals=[(str(n),"Unavailable" if pd.isna(v) else "Bullish" if v>0 else "Bearish" if v<0 else "Neutral") for n,v in latest.items()]
    palette={"Bullish":("#34d399","▲"),"Bearish":("#fb7185","▼"),"Neutral":("#fbbf24","●"),"Unavailable":("#B8C5D6","—")}
    counts={k:sum(signal==k for _,signal in signals) for k in palette}
    total=len(signals)
    labels="".join(f'<div class="ct-legend"><span style="color:{color}">{symbol} {kind}</span><strong>{counts[kind]} · {100*counts[kind]/total if total else 0:.1f}%</strong></div>' for kind,(color,symbol) in palette.items())
    offset=0
    segments=[]
    for kind,(color,_) in palette.items():
        pct=100*counts[kind]/total if total else 0
        if pct: segments.append(f"{color} {offset:.6f}% {offset+pct:.6f}%")
        offset+=pct
    gradient="conic-gradient("+",".join(segments)+")" if segments else "#334155"
    donut=f'<div class="ct-donut" role="img" aria-label="Technical indicator distribution" style="background:{gradient}"><div class="ct-hole"><strong>{total}</strong><span>Indicators</span></div></div>'
    cells="".join(f'<div class="ct-cell"><span>{escape(name)}</span><strong style="color:{palette[signal][0]}">{palette[signal][1]} {signal}</strong></div>' for name,signal in signals)
    groups={
        "Valuation":("Mayer multiple","200-week valuation","ATH drawdown valuation","Pi Cycle overheating"),
        "Trend":("200-day trend","90-day momentum"),
        "Momentum":("RSI extremes","MACD crossover","RSI divergence proxy"),
        "Structure":("20-day structure breakout","Wyckoff range proxy"),
        "Liquidity & volume":("Liquidity sweep proxy","Volume climax proxy"),
    }
    lookup=dict(signals)
    def group_state(names):
        values=[lookup.get(n,"Unavailable") for n in names]
        if "Bullish" in values and "Bearish" in values: return "Mixed"
        if "Unavailable" in values: return "Incomplete"
        if "Bullish" in values: return "Bullish evidence"
        if "Bearish" in values: return "Bearish evidence"
        return "Neutral"
    states={k:group_state(v) for k,v in groups.items()}
    colors={"Mixed":"#fbbf24","Incomplete":"#B8C5D6","Bullish evidence":"#34d399","Bearish evidence":"#fb7185","Neutral":"#B8C5D6"}
    group_html="".join(f'<div class="ct-group"><span>{escape(k)}</span><strong style="color:{colors[v]}">{v}</strong></div>' for k,v in states.items())
    if states["Valuation"]=="Bullish evidence" and states["Trend"]=="Bearish evidence":
        assessment="Valuation / trend conflict"
        explanation="Valuation signals suggest potential value, while trend signals remain bearish. Oversold conditions alone do not establish a bottom."
    elif states["Trend"]=="Bullish evidence" and lookup.get("20-day structure breakout")=="Bullish":
        assessment="Bullish trend and structure evidence"
        explanation="Trend and breakout indicators align; retest and independent confirmation remain necessary."
    elif states["Trend"]=="Bearish evidence":
        assessment="Bearish trend evidence"
        explanation="Trend indicators remain negative; monitor structure and momentum for a sustained change."
    else:
        assessment="Mixed or incomplete technical evidence"
        explanation="No clear trend conclusion from this indicator set alone."
    watch="Monitor 20-day structure, MACD and trend alignment; verify retest and volume separately."
    summary=f'<div class="ct-insight"><strong>{assessment}</strong><span>{explanation}</span><span class="ct-watch">Next to monitor: {watch}</span></div><div class="ct-groups">{group_html}</div>'
    st.html("""<style>.ct-panel{background:linear-gradient(135deg,#081b2b,#0b293d);border:1px solid #334155;border-radius:12px;padding:12px;color:#F8FAFC;font:15px/1.45 Segoe UI,Arial,sans-serif}.ct-insight{display:flex;flex-direction:column;gap:4px;background:#091f31;border-left:3px solid #60A5FA;border-radius:6px;padding:10px 12px;margin-bottom:10px}.ct-insight strong{font-size:16px;color:#93C5FD}.ct-watch{color:#D5DFEC;font-size:15px}.ct-groups{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:6px;margin-bottom:12px}.ct-group{display:flex;flex-direction:column;gap:3px;padding:7px 9px;background:#091f31;border-radius:6px}.ct-group strong{font-size:15px}.ct-title{font-size:20px;font-weight:700;margin-bottom:8px}.ct-layout{display:grid;grid-template-columns:minmax(180px,1fr) minmax(0,2.5fr);gap:16px;align-items:center}.ct-donut{position:relative;overflow:hidden;width:138px;height:138px;border-radius:50%;display:grid;place-items:center;margin:0 auto 10px}.ct-donut:before{content:"";position:absolute;inset:0;border-radius:50%;background:conic-gradient(transparent 70%,#67e8f955);animation:v8sentiment 6s linear infinite;pointer-events:none}@keyframes v8sentiment{to{transform:rotate(360deg)}}@media(prefers-reduced-motion:reduce){.ct-donut:before{animation:none}}.ct-hole{position:relative;width:100px;height:100px;border-radius:50%;background:linear-gradient(135deg,#081b2b,#0b293d);display:flex;flex-direction:column;align-items:center;justify-content:center;color:#F8FAFC}.ct-hole strong{font-size:27px;line-height:1.1}.ct-hole span{font-size:13px;color:#D5DFEC}.ct-chart{max-width:260px;width:100%;justify-self:center}.ct-legend{display:flex;justify-content:space-between;gap:8px;font-size:15px}.ct-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px 10px}.ct-cell{display:flex;justify-content:space-between;align-items:center;gap:8px;background:#091f31;border-radius:6px;padding:7px 10px}.ct-cell strong{font-weight:700;white-space:nowrap;font-size:15px}.ct-note{color:#D5DFEC;font-size:13px;margin-top:8px}@media(max-width:950px){.ct-grid{grid-template-columns:1fr}}@media(max-width:600px){.ct-layout{grid-template-columns:1fr}}</style>"""+f'<section class="ct-panel"><div class="ct-title">Technical intelligence</div>{summary}<div class="ct-layout"><div class="ct-chart">{donut}{labels}</div><div class="ct-grid">{cells}</div></div><div class="ct-note">Counts are not probabilities; indicators may be correlated. Not a confirmed entry signal.</div></section>')

    with st.expander("BTC Closure & Liquidity Intelligence — Preview", expanded=True):
        try:
            from btc_closure_preview import render as render_closure
            render_closure(d)
        except Exception:
            st.warning("Closure preview unavailable for the current data.")

def _dark_chart(fig,height,margin):
    fig.update_layout(template="plotly_dark",paper_bgcolor="#151E2E",plot_bgcolor="#101827",font=dict(family="Segoe UI, Arial, sans-serif",size=15,color="#F8FAFC"),height=height,margin=margin)
    fig.update_xaxes(gridcolor="#334155",tickfont=dict(size=14,color="#D5DFEC"))
    fig.update_yaxes(gridcolor="#334155",tickfont=dict(size=14,color="#D5DFEC"))
    st.plotly_chart(fig,use_container_width=True,theme=None,config={"displaylogo":False})
