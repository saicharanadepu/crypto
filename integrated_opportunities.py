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
    try:
        from unlock_pulse import fetch
        pulse=fetch()
        events=[]
        for e in pulse['events']:
            if not isinstance(e,dict) or not e.get('sym') or not e.get('date'): continue
            docs=(e.get('verify') or {}).get('docs') or {}
            b=pd.to_numeric(e.get('B'),errors='coerce')
            events.append({'Pair':str(e['sym']).upper()+'USDT','Coin':e.get('name'),'Unlock UTC':e['date'],'Unlock USD':e.get('usd'),'Float impact %':float(b)*100 if pd.notna(b) else None,'Recipient':str(e.get('alloc') or ''),'Status':'Unconfirmed' if e.get('date_unconfirmed') else 'Disputed' if docs.get('match') in ('date_differs','amount_differs') else 'Provider reported','Source URL':'https://billibo6.github.io/unlockpulse/unlock/'+str(e.get('slug',''))+'.html','Provider':'Unlock Pulse'})
        u['events']=events+[e for e in u.get('events',[]) if (e.get('Pair'),str(e.get('Unlock UTC'))[:10]) not in {(x['Pair'],str(x['Unlock UTC'])[:10]) for x in events}]
        u['pulse_retrieved']=pd.Timestamp.now(tz='UTC').isoformat()
    except Exception as e: errors.append('Unlock Pulse unavailable: '+str(e))
    return rows,u,errors

def news_impact(items):
    rules=[
        ('Positive','Adoption or integration',r'\b(partners with|partnership with|integrates with|adopts|adoption|mainnet launch|launches mainnet)\b'),
        ('Positive','Supply reduction',r'\b(token burn|burns tokens|buyback|buybacks)\b'),
        ('Positive','Regulatory or listing approval',r'\b(etf approved|approval granted|listing approved|lists on)\b'),
        ('Negative','Security incident',r'\b(hack|hacked|exploit|exploited|security breach|stolen|rug pull)\b'),
        ('Negative','Regulatory or exchange risk',r'\b(lawsuit|sued|delisting|delisted|trading suspended|withdrawals suspended|charges filed)\b'),
        ('Negative','Operational disruption',r'\b(network outage|chain halted|insolvency|bankruptcy|shuts down)\b'),
    ]
    evidence=[]
    for item in items:
        headline=item.get('Headline','')
        hits=[(side,reason) for side,reason,pattern in rules if re.search(pattern,headline,re.I)]
        uncertain=bool(re.search(r'\b(not|denies|denied|rumor|rumour|could|might|may|alleged|allegedly|fake|reportedly|avoids|prevents|fixes|patched)\b|\?',headline,re.I))
        sides={side for side,_ in hits}
        label='Unknown' if uncertain else 'Mixed' if len(sides)>1 else next(iter(sides)) if sides else 'Neutral'
        evidence.append({**item,'Impact':label,'Reason':'; '.join(reason for _,reason in hits) if hits else 'No clear directional catalyst in headline','Confidence':'Low — headline only; attribution and context unverified'})
    labels={x['Impact'] for x in evidence}
    overall='Mixed' if 'Mixed' in labels or {'Positive','Negative'}<=labels else 'Negative' if 'Negative' in labels else 'Positive' if 'Positive' in labels else 'Unknown' if not labels or 'Unknown' in labels else 'Neutral'
    return overall,evidence

def combined_outlook(row, events, news):
    import math
    def number(x):
        try:
            n=float(x)
            return n if math.isfinite(n) else None
        except (TypeError,ValueError): return None
    structure=str(row.get('SMC structure',''))
    stage=str(row.get('SMC stage',''))
    signal=str(row.get('Signal',''))
    technical='Bearish' if signal=='EXIT REVIEW' or structure.startswith(('Bearish','Initial bearish')) else 'Bullish' if structure.startswith(('Bullish','Initial bullish')) or stage=='Technical confirmation' else 'Neutral' if stage=='Wait' else 'Unavailable'
    impacts=[number(e.get('Float impact %')) for e in events]
    known=[x for x in impacts if x is not None and x>=0]
    pressure='Elevated' if known and max(known)>=3 else 'Moderate' if known and max(known)>=1 else 'Lower reported impact' if known else 'Unquantified event' if events else 'Unknown coverage'
    reasons=[]
    if technical!='Unavailable': reasons.append('Technical: '+technical+' ('+structure+')')
    if news not in ('Unknown','Neutral'): reasons.append('Headline evidence: '+news)
    if events: reasons.append('Unlock: '+pressure+'; provider schedule requires verification')
    positive=technical=='Bullish' or news=='Positive'
    negative=technical=='Bearish' or news=='Negative' or pressure=='Elevated'
    if news=='Mixed' or (positive and negative): outlook='Mixed / caution'
    elif negative: outlook='Negative bias'
    elif positive: outlook='Positive bias'
    elif technical=='Neutral': outlook='Neutral / wait'
    elif events: outlook='Unlock watch / caution'
    elif news=='Neutral': outlook='Neutral news / wait'
    else: outlook='Insufficient evidence'
    if signal=='EXIT REVIEW': action='Review support breakdown'
    elif negative or news=='Mixed' or events: action='Review catalyst and supply risk'
    elif stage=='Technical confirmation': action='Technical candidate; verify external risks'
    elif stage=='Pending retest': action='Wait for retest'
    else: action='Wait for confirmation'
    return {'Overall outlook':outlook,'Technical bias':technical,'Supply pressure':pressure,'Research action':action,'Outlook evidence':'; '.join(reasons) or 'No directional evidence available'}

def dashboard(df):
    st.caption('Coin news, upcoming token unlocks and technical entry evidence in one list. Spot research only.')
    if st.button('Refresh news and unlock data',key='refresh_event_feeds'): context.clear(); __import__('unlock_pulse').fetch.clear()
    rows,u,errors=context()
    st.caption(f'News articles retrieved: {len(rows)} | Unlock records retrieved: {len(u.get("events",[]))}')
    if errors:
        with st.expander('Data connection details'):
            for e in errors: st.caption(e)
    aliases={'BTCUSDT':'Bitcoin','ETHUSDT':'Ethereum','SOLUSDT':'Solana','LINKUSDT':'Chainlink','AAVEUSDT':'Aave','MOVEUSDT':'Movement Network','PIPPINUSDT':'Pippin','BULLAUSDT':'Bulla','ZROUSDT':'LayerZero','STRKUSDT':'Starknet','IOTAUSDT':'IOTA','GMTUSDT':'Stepn','ARBUSDT':'Arbitrum','OPUSDT':'Optimism','SUIUSDT':'Sui','APTUSDT':'Aptos','AVAXUSDT':'Avalanche','DOGEUSDT':'Dogecoin','XRPUSDT':'XRP','ADAUSDT':'Cardano','DOTUSDT':'Polkadot','WUSDT':'Wormhole','NEARUSDT':'NEAR Protocol','HBARUSDT':'Hedera','TONUSDT':'Toncoin','BNBUSDT':'BNB','ZKUSDT':'ZKsync','SEIUSDT':'Sei Network','INJUSDT':'Injective'}
    now=pd.Timestamp.now(tz='UTC')
    try: fresh=0<=(now-pd.Timestamp(u['timestamp'])).total_seconds()<=26*3600
    except Exception: fresh=False
    horizon=st.radio('Days',[7,15,30,60],index=2,horizontal=True,key='coin_event_days')
    st.caption('Upcoming unlocks and recent news within the selected window are combined automatically.')
    st.caption('Unlock Pulse: third-party calendar, maximum 60-day coverage. Ticker identity and dates require verification.')
    from email.utils import parsedate_to_datetime
    news_index={}
    for p,term in aliases.items():
        matches=[]
        for x in rows:
            try:
                date=pd.Timestamp(parsedate_to_datetime(x['Published']))
                if date.tzinfo is None: continue
                if 0<=(now-date).total_seconds()<=horizon*86400 and re.search(r'(?<!\w)'+re.escape(term)+r'(?!\w)',x['Headline'],re.I): matches.append((date,x))
            except Exception: continue
        news_index[p]=[x for _,x in sorted(matches,key=lambda z:z[0],reverse=True)]
    impact_index={p:news_impact(items) for p,items in news_index.items()}
    unlock_index={}
    for e in u.get('events',[]):
        try:
            date=pd.Timestamp(e['Unlock UTC'])
            if date.tzinfo is None: continue
            if now.normalize()<=date<=now+pd.Timedelta(days=horizon): unlock_index.setdefault(e['Pair'],[]).append(e)
        except Exception: continue
    for p in unlock_index: unlock_index[p].sort(key=lambda e:pd.Timestamp(e['Unlock UTC']))
    v=df.copy()
    extra_pairs=sorted((set(unlock_index)|{p for p,items in news_index.items() if items})-set(v.Pair))
    if extra_pairs: v=pd.concat([v,pd.DataFrame({'Pair':extra_pairs,'Signal':'NO DATA'})],ignore_index=True)
    for c in ['SMC stage','SMC score','SMC structure','SMC entry low','SMC entry high','SMC stop','SMC target','SMC RR','SMC pending','SMC passed','4H candle end UTC']:
        if c not in v: v[c]=None
    v['SMC stage']=v['SMC stage'].fillna('Not analyzed')
    v['News matches']=v.Pair.map(lambda p:len(news_index.get(p,[])))
    v['Latest coin news']=v.Pair.map(lambda p:news_index[p][0]['Headline'] if news_index.get(p) else 'No matched headline' if p in aliases else 'Project alias not mapped')
    v['Upcoming unlocks']=v.Pair.map(lambda p:len(unlock_index.get(p,[])))
    v['Next unlock UTC']=v.Pair.map(lambda p:unlock_index[p][0]['Unlock UTC'] if unlock_index.get(p) else None)
    v['Unlock risk']=v.Pair.map(lambda p:('Provider reported; verify' if any(e.get('Provider')=='Unlock Pulse' for e in unlock_index.get(p,[])) else 'Reported unlock; review' if fresh else 'Stale reported unlock; review') if unlock_index.get(p) else 'Unknown / incomplete coverage')
    v['Decision']='WAIT / research required'
    v.loc[v['News matches'].gt(0),'Decision']='News catalyst research'
    v.loc[v['SMC stage'].eq('Early structure watch'),'Decision']='Early technical watch'
    v.loc[v['SMC stage'].eq('Pending retest'),'Decision']='Wait for retest'
    v.loc[v['SMC stage'].eq('Technical confirmation'),'Decision']='Technical candidate; external risk review'
    v.loc[v['Upcoming unlocks'].gt(0),'Decision']='Unlock event review'
    v.loc[v.Signal.eq('EXIT REVIEW'),'Decision']='Support breakdown / risk review'
    a,b,c=st.columns(3)
    a.metric('Coins with news',int(v['News matches'].gt(0).sum()))
    b.metric('Coins with reported unlocks',int(v['Upcoming unlocks'].gt(0).sum()))
    c.metric('Technical confirmations',int(v['SMC stage'].eq('Technical confirmation').sum()))
    if not fresh and not u.get('pulse_retrieved'): st.warning('Unlock data missing or stale; absence of events is not evidence of zero unlock risk.')
    v['News impact']=v.Pair.map(lambda p:impact_index.get(p,('Unknown',[]))[0])
    v['Catalyst outlook']=v.apply(lambda x:'Risk review' if x['News impact'] in ('Negative','Mixed') or x['Upcoming unlocks']>0 else 'Positive catalyst watch' if x['News impact']=='Positive' else 'Research / wait',axis=1)
    assessments=[combined_outlook(row,unlock_index.get(row.Pair,[]),row['News impact']) for _,row in v.iterrows()]
    for col in ['Overall outlook','Technical bias','Supply pressure','Research action','Outlook evidence']:
        v[col]=[x[col] for x in assessments]
    all_coins=v.copy()
    v=v[v['News matches'].gt(0)|v['Upcoming unlocks'].gt(0)].copy()
    v['Days to unlock']=v['Next unlock UTC'].map(lambda x:max(0,(pd.Timestamp(x).date()-now.date()).days) if pd.notna(x) else None)
    v['Unlock USD']=v.Pair.map(lambda p:unlock_index[p][0].get('Unlock USD') if unlock_index.get(p) else None)
    v['Float impact %']=v.Pair.map(lambda p:unlock_index[p][0].get('Float impact %') if unlock_index.get(p) else None)
    v['Event type']=v.apply(lambda x:'News + unlock' if x['News matches'] and x['Upcoming unlocks'] else 'Unlock' if x['Upcoming unlocks'] else 'News',axis=1) if not v.empty else pd.Series(dtype=str)
    q=st.text_input('Search coin')
    v=v[v.Pair.str.contains(q,case=False,regex=False)].sort_values(['Days to unlock','News matches'],ascending=[True,False],na_position='last')
    cols=['Pair','Event type','Days to unlock','Next unlock UTC','Unlock USD','Float impact %','Latest coin news','News impact','Overall outlook','Technical bias','Supply pressure','Research action','Unlock risk']
    selection=st.dataframe(v[cols],hide_index=True,use_container_width=True,on_select='rerun',selection_mode='single-row',key='event_coin_table_'+str(horizon)+'_'+q)
    if not v.empty: st.download_button('Export coin opportunities',v[cols].to_csv(index=False),'coin_opportunities.csv')
    else: st.info('No matching sourced events retrieved. You can still inspect any tracked coin below; it is not an event-confirmed opportunity.')
    selected=selection.selection.rows
    choices=all_coins.Pair.tolist()
    if choices:
        default=v.iloc[selected[0]].Pair if selected and selected[0]<len(v) else v.iloc[0].Pair if not v.empty else choices[0]
        p=default if selected and selected[0]<len(v) else st.selectbox('Select coin for technical analysis',choices,index=choices.index(default),key='inspect_event_'+default)
        v=all_coins
        st.markdown('### '+p+' — technical research')
        row=v[v.Pair.eq(p)].iloc[0].copy()
        saved=st.session_state.get('event_coin_refresh')
        refresh=st.button('Refresh selected coin analysis',key='refresh_event_coin')
        if refresh or (selected and row.get('SMC stage')=='Not analyzed' and not (saved and saved[0]==p)):
            try:
                from providers import Router,AUTO
                from zones import zones
                from timeframes import multi
                with st.spinner('Retrieving selected coin candles...'):
                    d,h,source,symbol,notes=Router(AUTO).load(p)
                    result={**smc(d,h),**zones(d,h),**multi(d,h),'4H candle end UTC':pd.to_datetime(h.end.iloc[-1],unit='ms',utc=True).isoformat()}
                    st.session_state['event_coin_refresh']=(p,result)
            except Exception as e: st.warning('Selected coin data unavailable: '+str(e))
        saved=st.session_state.get('event_coin_refresh')
        if saved and saved[0]==p:
            for k,val in saved[1].items(): row[k]=val
        st.subheader('Coin news and catalysts')
        impact,evidence=impact_index.get(p,('Unknown',[]))
        assessment=combined_outlook(row,unlock_index.get(p,[]),impact)
        a,b,c=st.columns(3)
        a.metric('Overall outlook',assessment['Overall outlook'])
        b.metric('Technical bias',assessment['Technical bias'])
        c.metric('Supply pressure',assessment['Supply pressure'])
        st.write(assessment['Outlook evidence'])
        st.write('Research action: '+assessment['Research action'])
        st.caption('News impact: '+impact+' | Directional outlook is a heuristic, not a forecast.')
        st.caption('Rule-based headline screening, not verified sentiment or a price prediction.')
        if evidence: st.dataframe(pd.DataFrame(evidence),hide_index=True,column_config={'URL':st.column_config.LinkColumn('Source')})
        if not news_index.get(p): st.info('No matched recent headline; coverage is incomplete.')
        st.subheader('Upcoming token unlocks')
        ev=unlock_index.get(p,[])
        if ev: st.dataframe(pd.DataFrame(ev),hide_index=True)
        else: st.info('No sourced event retrieved for this window; unlock risk remains unknown.')
        st.subheader('SMC entry evidence')
        def fmt(x):
            return f'{float(x):.8g}' if pd.notna(x) else 'Unavailable'
        st.write('Structure:',row.get('SMC structure'),' | Setup:',row.get('SMC stage'))
        a,b,c=st.columns(3)
        a.metric('Entry zone',fmt(row.get('SMC entry low'))+' – '+fmt(row.get('SMC entry high')))
        b.metric('Invalidation',fmt(row.get('SMC stop')))
        c.metric('Target',fmt(row.get('SMC target')))
        st.write('Risk/reward:',fmt(row.get('SMC RR')),' | Technical score:',fmt(row.get('SMC score')))
        st.caption('4H candle close UTC: '+str(row.get('4H candle end UTC') or 'Unavailable'))
        st.subheader('What to do — conditional technical plan')
        if impact in ('Negative','Mixed') or ev: st.warning('External catalyst risk: verify headline context and unlock schedule before acting on technical signals.')
        if row.get('Signal')=='EXIT REVIEW' or row.get('SMC structure') in ('Bearish CHoCH','Bearish BOS'):
            st.warning('Risk review: bearish structure or support breakdown. Review existing exposure; no confirmed long entry.')
        elif row.get('SMC stage')=='Technical confirmation':
            st.info('Technical candidate: verify current price, event risk and fundamentals before considering entry. Use the displayed invalidation and resistance targets.')
        elif row.get('SMC stage')=='Pending retest': st.info('Wait for a closed retest and remaining entry confirmations.')
        else: st.info('Wait for confirmed structure and entry evidence. No confirmed entry.')
        st.subheader('Support and resistance / exit references')
        levels=[]
        for i in range(1,4):
            levels.append({'Level':i,'Support':row.get(f'Support {i}'),'Support source':row.get(f'Support {i} source'),'Resistance':row.get(f'TP{i}'),'Resistance source':row.get(f'TP{i} source')})
        st.dataframe(pd.DataFrame(levels),hide_index=True,use_container_width=True)
        st.write('Daily support:',fmt(row.get('1D Next support')),' | Daily resistance:',fmt(row.get('1D Next TP')))
        st.write('4H support:',fmt(row.get('4H Next support')),' | 4H resistance:',fmt(row.get('4H Next TP')))
        if row.get('SMC stage')=='Not analyzed': st.info('Run Scan live market to populate technical levels. Missing levels are not estimated.')
        st.write('Passed: '+str(row['SMC passed']))
        st.write('Pending: '+str(row['SMC pending']))
        st.caption('Entry zone is a historical retest reference. News matches are not sentiment or verified catalysts. Technical confirmation is not investment approval.')
