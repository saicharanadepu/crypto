import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

def render_result(st,tf,ref,current,result,threshold,symbol):
    current=current[current.timestamp>ref.timestamp.iloc[-1]].reset_index(drop=True)
    score=result["score"]
    a,b,c=st.columns(3)
    a.metric("Similarity",f"{score:.1f}%",f"{score-threshold:+.1f} pp vs threshold")
    b.metric("Signal","Confirmed" if result["confirmed"] else "WAIT")
    c.metric("Direction",result["direction"] if result["confirmed"] else "—")
    st.progress(min(1.,max(0.,score/100)))
    if result["confirmed"]:
        a,b,c=st.columns(3)
        for col,key,label in [(a,"entry","Entry"),(b,"stop","Stop loss"),(c,"target","Target")]:
            col.metric(label,f"{result[key]:,.8g} USDT")
    else:
        st.caption("No entry: similarity below threshold or structural breakout not confirmed.")
    show_swings=st.checkbox("Show swing overlay",value=False,key="swings_"+symbol+tf)
    fig=make_subplots(rows=2,cols=1,vertical_spacing=.14,subplot_titles=("Historical reference · actual price","Current market · actual price"))
    for row,frame,points in [(1,ref,result["reference"]),(2,current,result["current"])]:
        if row==2: frame=frame.iloc[points[0][0]:]
        x=pd.to_datetime(frame.timestamp,unit="s",utc=True)
        fig.add_trace(go.Candlestick(x=x,open=frame.open,high=frame.high,low=frame.low,close=frame.close,increasing_line_color="#26a69a",increasing_fillcolor="#26a69a",decreasing_line_color="#ef5350",decreasing_fillcolor="#ef5350",name="OHLC"),row=row,col=1)
        original=ref if row==1 else current
        if show_swings: fig.add_trace(go.Scatter(x=[pd.to_datetime(original.timestamp.iloc[i],unit="s",utc=True) for i,_,_ in points],y=[p for _,_,p in points],mode="lines",line=dict(color="#60a5fa",width=1.4),name="Confirmed swings",hovertemplate="%{x|%Y-%m-%d %H:%M} UTC<br>Price %{y:.8g}<extra></extra>"),row=row,col=1)
        fig.update_xaxes(range=[x.iloc[max(0,len(x)-150)],x.iloc[-1]],type="date",rangeslider_visible=False,showspikes=True,spikemode="across",spikesnap="cursor",spikecolor="#94a3b8",showgrid=True,gridcolor="#202b3a",row=row,col=1)
        fig.update_yaxes(side="right",title_text="USDT",showspikes=True,spikemode="across",spikecolor="#94a3b8",gridcolor="#202b3a",row=row,col=1)
    if result["confirmed"]:
        for key,color in [("entry","#60a5fa"),("stop","#f23645"),("target","#089981")]:
            fig.add_hline(y=result[key],line_color=color,line_dash="dash",annotation_text=key.upper(),row=2,col=1)
    fig.update_layout(height=760,paper_bgcolor="#0e1522",plot_bgcolor="#0e1522",font=dict(color="#cbd5e1"),margin=dict(l=15,r=75,t=45,b=35),hovermode="x",dragmode="pan",showlegend=False)
    st.plotly_chart(fig,use_container_width=True,config={"scrollZoom":True,"displaylogo":False},key="pattern_price_"+symbol+tf)
    st.caption("UTC · actual USDT prices. Latest 150 candles visible initially; zoom out or pan to inspect the entire range. Swing overlay is optional.")
