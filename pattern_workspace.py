import streamlit as st
import pandas as pd
import json
from pathlib import Path
from historical_pattern import detect_pattern, detect_swing, swing_points
from altcoin_market_data import candles
from altcoin_asset_intelligence import universe
FRAMES={"15m":900,"30m":1800,"1h":3600,"4h":14400,"1d":86400}
ROOT=Path(__file__).resolve().parent/"data"/"pattern_research"
def render():
    st.subheader("Historical Pattern Intelligence")
    st.caption("Independent experimental PAT01 research · closed candles · paper only")
    symbol=st.selectbox("Asset",list(dict.fromkeys(["BTCUSDT", *universe()])),key="pattern_asset")
    tf=st.selectbox("Timeframe",list(FRAMES),key="pattern_tf")
    try:
        d=candles(symbol,FRAMES[tf])
        signals=[fn(d,s,name) for fn,name in [(detect_pattern,"Historical analog breakout"),(detect_swing,"Historical swing breakout")] for s in (1,-1)]
        st.dataframe(pd.DataFrame(signals),hide_index=True)
        import plotly.graph_objects as go
        fig=go.Figure(go.Candlestick(x=pd.to_datetime(d.timestamp,unit="s",utc=True),open=d.open,high=d.high,low=d.low,close=d.close))
        pivots=swing_points(d)
        if pivots:
            fig.add_scatter(x=[pd.to_datetime(d.timestamp.iloc[i],unit="s",utc=True) for i,_,_ in pivots],y=[p for _,_,p in pivots],mode="lines+markers",name="Confirmed swings")
        for r in signals:
            if r["Stage"]=="RETEST":
                for k,color in [("Reference entry","blue"),("Stop","red"),("TP2","green")]:
                    fig.add_hline(y=r[k],line_color=color,annotation_text=r["Strategy ID"]+" "+r["Direction"]+" "+k)
        fig.update_layout(xaxis_rangeslider_visible=False)
        st.plotly_chart(fig,use_container_width=True)
    except Exception as e: st.warning("Market data unavailable: "+str(e))
    st.markdown("### Custom historical pattern configuration")
    from datetime import date,timedelta
    from pattern_custom import historical_range,compare,comparable_current
    with st.form("custom_pattern_config"):
        a,b=st.columns(2)
        start=a.date_input("Historical start date",date.today()-timedelta(days=60))
        end=b.date_input("Historical end date",date.today()-timedelta(days=30))
        run=st.form_submit_button("Run historical pattern comparison")
    if run:
        try:
            ref,source=historical_range(symbol,FRAMES[tf],start,end)
            current=comparable_current(symbol,FRAMES[tf],ref)
            if ref.timestamp.iloc[-1]>=current.timestamp.iloc[0]: raise ValueError("Historical and current candle windows overlap; select an earlier reference range")
            result=compare(ref,current)
            st.metric("Swing similarity",f"{result['score']:.1f}%")
            st.caption("Shape similarity, not probability or verified win rate · "+source)
            st.write({k:v for k,v in result.items() if k not in ("reference","current")})
            import plotly.graph_objects as go
            overlay=go.Figure()
            for name,points in [("Historical template",result["reference"]),("Current swings",result["current"])]:
                prices=[p for _,_,p in points]; first=prices[0]
                overlay.add_scatter(x=list(range(len(prices))),y=[100*(p/first-1) for p in prices],mode="lines+markers",name=name)
            overlay.update_layout(xaxis_title="Swing pivot number",yaxis_title="Change from first pivot (%)")
            st.plotly_chart(overlay,use_container_width=True)
        except Exception as e: st.warning(str(e))
    rows=[]
    for p in ROOT.glob("*.json"):
        try: rows.extend(json.loads(p.read_text()).get("trades",[]))
        except (ValueError,OSError): continue
    if not rows:
        st.info("No independent pattern paper trades published yet.")
        return
    frame=pd.DataFrame(rows)
    closed=frame[frame.status.isin(["SL","TP"])]
    a,b,c=st.columns(3)
    a.metric("Executed",len(frame)); b.metric("Open",int((frame.status=="OPEN").sum())); c.metric("Realized net USDT",round(closed.net.sum(),4) if len(closed) else "—")
    st.dataframe(frame,hide_index=True)
