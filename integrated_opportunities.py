import pandas as pd
import streamlit as st
import requests,re
from news import headlines

def smc(d,h):
    def structure(f):
        highs=[]; lows=[]; trend=0; event='None'; sweep=-999; break_i=-999; level=None; origin=None; gap=None
        atr=pd.concat([f.high-f.low,(f.high-f.close.shift()).abs(),(f.low-f.close.shift()).abs()],axis=1).max(axis=1).rolling(14).mean()
        for i in range(4,len(f)):
            j=i-2; w=f.iloc[j-2:j+3]; c=f.iloc[i]; prev=f.iloc[i-1]
            if f.high.iloc[j]==w.high.max() and (w.high==w.high.max()).sum()==1: highs.append((j,float(f.high.iloc[j])))
            if f.low.iloc[j]==w.low.min() and (w.low==w.low.min()).sum()==1: lows.append((j,float(f.low.iloc[j])))
            if lows and c.low<lows[-1][1]<c.close: sweep=i
            if highs and prev.close<=highs[-1][1]<c.close:
                event='Bullish CHoCH' if trend==-1 else 'Bullish BOS' if trend==1 else 'Initial bullish break'
                trend=1;break_i=i;level=highs[-1][1];gap=None;origin=None
                for k in range(i-1,max(-1,i-9),-1):
                    if f.close.iloc[k]<f.open.iloc[k]:
                        origin=(float(f.low.iloc[k]),float(f.high.iloc[k]));break
            elif lows and prev.close>=lows[-1][1]>c.close:
                event='Bearish CHoCH' if trend==1 else 'Bearish BOS' if trend==-1 else 'Initial bearish break'
                trend=-1;break_i=i;level=None;origin=None;gap=None
            if trend==1 and i-break_i<=3 and c.low>f.high.iloc[i-2] and f.close.iloc[i-1]-f.open.iloc[i-1]>=atr.iloc[i-1]:
                gap=(float(f.high.iloc[i-2]),float(c.low),i)
            if origin and c.close<origin[0]: origin=None
            if gap and i>gap[2] and c.low<=gap[0]: gap=None
        return trend,event,break_i,sweep,level,origin,gap,float(atr.iloc[-1]),highs
    dt,*_=structure(d)
    trend,event,b,s,level,ob,gap,atr,highs=structure(h)
    c=h.iloc[-1]; p=float(c.close); n=len(h)-1
    rv=float(c.volume/h.volume.iloc[-21:-1].mean()) if h.volume.iloc[-21:-1].mean()>0 else 0
    overlap=(max(ob[0],gap[0]),min(ob[1],gap[1])) if ob and gap else None
    zone=overlap if overlap and overlap[0]<overlap[1] else None
    retest=bool(zone and n>gap[2] and c.low<=zone[1] and c.high>=zone[0] and p>zone[1] and p>c.open)
    stop=zone[0]-.25*atr if zone else None
    targets=sorted(set(v for _,v in highs if v>p))
    target=targets[0] if targets else None
    rr=(target-p)/(p-stop) if target and stop and 0<stop<p<target else None
    checks={'Daily bullish structure':dt==1,'Recent bullish structure break':trend==1 and n-b<=12 and event in ('Bullish BOS','Bullish CHoCH'),'Pre-break sell-side sweep':0<=b-s<=12,'OB/FVG overlap':bool(zone),'Closed retest':retest,'RVOL >= 1.5':rv>=1.5,'RR >= 2':rr is not None and rr>=2}
    score=sum(checks.values())/len(checks)*100
    status='Technical confirmation' if all(checks.values()) else 'Pending retest' if trend==1 and zone and not retest and n-b<=12 else 'Early structure watch' if trend==1 and n-b<=12 else 'Wait'
    return {'SMC stage':status,'SMC score':round(score),'SMC structure':event,'SMC passed':'; '.join(k for k,v in checks.items() if v),'SMC pending':'; '.join(k for k,v in checks.items() if not v),'SMC entry low':zone[0] if zone else None,'SMC entry high':zone[1] if zone else None,'SMC stop':stop,'SMC target':target,'SMC RR':rr,'SMC RVOL':rv,'SMC reference close':p}

@st.cache_data(ttl=300,show_spinner=False)
def context():
    rows,errors=headlines()
    try:
        r=requests.get('https://raw.githubusercontent.com/saicharanadepu/crypto/main/data/unlocks.json',timeout=8);r.raise_for_status();u=r.json()
    except Exception as e: u={};errors.append('Unlock snapshot unavailable: '+str(e))
    return rows,u,errors

def dashboard(df):
    st.subheader('Integrated opportunity intelligence')
    st.caption('Spot research • closed candles • strict SMC checklist • no automatic orders')
    if 'SMC stage' not in df: st.info('Run a fresh market scan to populate SMC evidence.');return
    rows,u,errors=context()
    for e in errors: st.caption(e)
    aliases={'BTCUSDT':'Bitcoin','ETHUSDT':'Ethereum','SOLUSDT':'Solana','LINKUSDT':'Chainlink','AAVEUSDT':'Aave','MOVEUSDT':'Movement Network','PIPPINUSDT':'Pippin','BULLAUSDT':'Bulla'}
    v=df[df['SMC stage'].notna()].copy()
    now=pd.Timestamp.now(tz='UTC')
    try: fresh=0<=(now-pd.Timestamp(u['timestamp'])).total_seconds()<=26*3600
    except Exception: fresh=False
    def news(p):
        term=aliases.get(p)
        return [x for x in rows if term and re.search(r'(?<!\w)'+re.escape(term)+r'(?!\w)',x['Headline'],re.I)]
    def unlock(p):
        events=[]
        for e in u.get('events',[]):
            try:
                days=(pd.Timestamp(e['Unlock UTC'])-now).total_seconds()/86400
                if e['Pair']==p and 0<=days<=30: events.append(e)
            except Exception: continue
        return events
    v['News matches']=v.Pair.map(lambda p:len(news(p)))
    v['Unlock risk']=v.Pair.map(lambda p:'Reported event within 30d; review' if unlock(p) else 'Unknown / incomplete coverage')
    v['Decision']='WAIT / research required'
    v.loc[v['SMC stage'].eq('Technical confirmation'),'Decision']='Technical candidate — verify fundamentals & unlocks'
    v.loc[v.Signal.eq('EXIT REVIEW'),'Decision']='Risk review — support breakdown'
    if not fresh: st.warning('Unlock snapshot missing or stale. No coin receives a cleared unlock-risk status.')
    focus=st.selectbox('Opportunity focus',['All SMC observations','Technical confirmation','Pending retest','Early structure watch','Wait'])
    if focus!='All SMC observations': v=v[v['SMC stage'].eq(focus)]
    q=st.text_input('Search opportunity coin')
    v=v[v.Pair.str.contains(q,case=False,regex=False)].sort_values('SMC score',ascending=False)
    cols=['Pair','SMC stage','SMC score','Decision','SMC entry low','SMC entry high','SMC stop','SMC target','SMC RR','News matches','Unlock risk','SMC pending']
    st.dataframe(v[cols],hide_index=True,use_container_width=True)
    st.download_button('Export integrated opportunities',v[cols].to_csv(index=False),'integrated_opportunities.csv')
    if not v.empty:
        p=st.selectbox('Inspect opportunity',v.Pair.tolist())
        row=v[v.Pair.eq(p)].iloc[0]
        st.write('Passed: '+str(row['SMC passed']))
        st.write('Pending: '+str(row['SMC pending']))
        st.caption('Entry zone is a historical retest reference; RR uses the confirmed candle close, not a hypothetical fill.')
        st.subheader('Related headlines')
        for x in news(p): st.write(x['Headline'],x['Published'],x['URL'])
        if not news(p): st.info('No matched headlines or verified alias. News coverage is incomplete.')
        st.subheader('Reported upcoming unlocks')
        ev=unlock(p)
        if ev: st.dataframe(pd.DataFrame(ev),hide_index=True)
        else: st.info('No sourced upcoming event retrieved; this does not establish zero unlock risk.')
