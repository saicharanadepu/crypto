"""In-app market alerts. Direction is a heuristic, not a trade signal."""
import os, re, sqlite3
from pathlib import Path
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
import streamlit as st
from news import headlines

CATEGORIES = {
    'Bitcoin': r'\b(bitcoin|btc)\b',
    'US economic news': r'\b(inflation|cpi|ppi|pce|payrolls|unemployment|gdp|treasury|jobs report)\b',
    'Federal Reserve': r'\b(federal reserve|fed|fomc|powell)\b',
    'Crypto regulations': r'\b(sec|cftc|regulation|regulatory|crypto bill)\b',
    'Security alerts': r'\b(hack|hacked|exploit|breach|quantum|stolen)\b',
    'Whale movements': r'\b(whale|exchange inflows|exchange outflows)\b',
    'Token unlocks': r'\b(unlock|unlocks|vesting)\b',
    'Global news': r'\b(tariffs|war|sanctions|geopolitical|oil prices|global markets)\b',
}
HOSTS = {'CoinDesk':'coindesk.com','Cointelegraph':'cointelegraph.com','Decrypt':'decrypt.co','CryptoSlate':'cryptoslate.com','Federal Reserve':'federalreserve.gov','BLS':'bls.gov','FRED':'stlouisfed.org','BEA':'bea.gov','SEC':'sec.gov'}
# Explicit event patterns, weighted by plausible BTC transmission channel.
RULES = [
    (r'\b(?:bitcoin|btc)\b.{0,80}\b(?:institutional purchases|record institutional demand|etf inflows surge)\b', 65, 'Reported institutional demand may support BTC'),
    (r'\b(?:crypto|bitcoin|btc)\b.{0,70}\b(?:ban enacted|trading ban takes effect)\b', -65, 'Enacted restrictions may reduce market access'),
    (r'\b(?:bitcoin|btc)\b.{0,70}\b(?:liquidations surge|record long liquidations)\b', -45, 'Reported deleveraging; subsequent direction remains uncertain'),
    (r'\b(?:fed|fomc|federal reserve)\b.{0,70}\b(?:holds rates steady|keeps rates unchanged)\b', 0, 'Rate hold alone does not establish a surprise'),
    (r'\b(?:fed|fomc|federal reserve)\b.{0,60}\b(?:cuts rates|cut interest rates|lowers rates)\b', 80, 'Easier monetary policy may support risk assets'),
    (r'\b(?:fed|fomc|federal reserve)\b.{0,60}\b(?:raises rates|hikes rates|raises interest rates)\b', -80, 'Tighter monetary policy may pressure risk assets'),
    (r'\b(?:inflation|cpi|pce)\b.{0,45}\b(?:below|cooler than|lower than)\s+(?:forecasts?|expectations|expected|estimates?)\b', 75, 'Downside inflation surprise may ease rate pressure'),
    (r'\b(?:inflation|cpi|pce)\b.{0,45}\b(?:above|hotter than|higher than)\s+(?:forecasts?|expectations|expected|estimates?)\b', -75, 'Upside inflation surprise may increase rate pressure'),
    (r'\b(?:payrolls|jobs growth|employment)\b.{0,45}\b(?:beats|above|exceeds)\s+(?:forecasts?|expectations|estimates?)\b', -40, 'Strong labor surprise may delay easing; growth effect can offset this'),
    (r'\b(?:bitcoin|btc)\b.{0,65}\b(?:etf|etfs)\b.{0,50}\b(?:net inflows|record inflows)\b', 75, 'Reported BTC ETF demand'),
    (r'\b(?:bitcoin|btc)\b.{0,65}\b(?:etf|etfs)\b.{0,50}\b(?:net outflows|record outflows)\b', -75, 'Reported BTC ETF selling pressure'),
    (r'\b(?:bitcoin|btc)\b.{0,60}\b(?:exchange inflows surge|exchange inflows rise)\b', -45, 'Potential exchange selling pressure, not confirmed sales'),
    (r'\b(?:bitcoin|btc)\b.{0,60}\b(?:exchange outflows surge|exchange outflows rise)\b', 45, 'Potential reduction in exchange supply'),
    (r'\b(?:crypto exchange|bitcoin exchange)\b.{0,50}\b(?:hacked|suffers a breach|suffers an exploit)\b', -60, 'Exchange security event may reduce risk appetite'),
]
def analyze(title):
    t = str(title).lower()
    rules = [
        (r'\b(?:etfs?|funds?)\b.{0,90}\binflows\b',75,80,'Fund demand'),
        (r'\b(?:etfs?|funds?)\b.{0,90}\boutflows\b',-75,80,'Fund redemptions'),
        (r'\b(?:cuts? (?:interest )?rates|rate cuts?|dovish)\b',65,80,'Monetary easing'),
        (r'\b(?:raises? (?:interest )?rates|rate hikes?|hawkish)\b',-65,80,'Monetary tightening'),
        (r'\b(?:inflation|cpi|ppi|pce)\b.{0,60}\b(?:above|higher than|hotter than)\b.{0,20}\b(?:expected|expectations|forecasts?)\b',-75,85,'Inflation upside surprise'),
        (r'\b(?:inflation|cpi|ppi|pce)\b.{0,60}\b(?:below|lower than|cooler than)\b.{0,20}\b(?:expected|expectations|forecasts?)\b',75,85,'Inflation downside surprise'),
        (r'\b(?:hacked|stolen|security breach|exploited)\b',-65,80,'Security incident'),
        (r'\b(?:token unlocks?|vesting release)\b',-40,60,'Potential additional supply'),
        (r'\b(?:exchange inflows|deposits? to exchanges?)\b',-45,65,'Potential selling pressure'),
        (r'\b(?:exchange outflows|withdrawals? from exchanges?)\b',45,65,'Potential supply reduction'),
        (r'\b(?:accumulates?|buys? bitcoin|buys? btc|institutional purchases)\b',45,65,'Reported demand'),
        (r'\b(?:bitcoin|btc|ethereum|eth|crypto)\b.{0,40}\b(?:surges?|rallies|soars?)\b',30,40,'Reported upward movement, not a forecast'),
        (r'\b(?:bitcoin|btc|ethereum|eth|crypto)\b.{0,40}\b(?:plunges?|slumps?|tumbles?)\b',-30,40,'Reported downward movement, not a forecast'),
    ]
    hits=[(s,i,r) for p,s,i,r in rules if re.search(p,t)]
    impact=max([i for s,i,r in hits]+[0])
    score,confidence,reason=0,25,'Insufficient directional evidence'
    label='Uncertain'
    if re.search(r'\b(?:moves?|transfers?)\b.{0,100}\b(?:new addresses|wallets?)\b',t):
        impact=max(impact,50)
        reason='Wallet transfer does not establish selling'
    elif re.search(r'\b(?:holds rates steady|keeps rates unchanged)\b',t):
        label,impact,confidence,reason='Neutral',50,70,'Rate hold; surprise not established'
    elif hits and not re.search(r'\b(?:not|no|denies|could|may|might|rumou?r|expected to)\b|\?',t) and not (any(s>0 for s,i,r in hits) and any(s<0 for s,i,r in hits)):
        score,_,reason=max(hits,key=lambda h:abs(h[0]))
        confidence=70 if abs(score)>=40 else 45
        label='Strong Bullish' if score>=70 else 'Bullish' if score>0 else 'Strong Bearish' if score<=-70 else 'Bearish'
    assets=', '.join(k for k,v in {'BTC':'bitcoin|btc','ETH':'ethereum|eth','SOL':'solana|sol','XRP':'xrp|ripple','MOVE':'movement network','PIPPIN':'pippin','LINK':'chainlink'}.items() if re.search(r'\b(?:'+v+r')\b',t))
    return dict(direction=label,score=score,impact=impact,confidence=confidence,reason=reason,assets=assets or 'Not identified')

LABELS=['Strong Bullish','Bullish','Neutral','Bearish','Strong Bearish','Uncertain']
def assess(title):
    a=analyze(title)
    return a['score'],a['reason']

def classify(title, source):
    t=title.lower()
    cats=[k for k,v in CATEGORIES.items() if re.search(v,t)]
    official={'Federal Reserve':'Federal Reserve','BLS':'US economic news','FRED':'US economic news','BEA':'US economic news','SEC':'Crypto regulations'}
    if source in official and official[source] not in cats: cats.append(official[source])
    return cats,assess(title)[0]

def connect():
    path=Path(os.environ.get('NEWS_ALERT_DB','data/news_alerts.sqlite3'))
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=10)
    db.execute('CREATE TABLE IF NOT EXISTS alerts (id TEXT PRIMARY KEY, title TEXT, source TEXT, url TEXT, published TEXT, categories TEXT, score INTEGER, seen INTEGER DEFAULT 0)')
    return db

@st.cache_data(ttl=300,show_spinner=False)
def collect(version=2):
    rows,errors=headlines()
    accepted=[]
    for row in rows:
        title=row['Headline']; source=row['Source']; url=row['URL']
        host=urlsplit(url).hostname or ''; allowed=HOSTS.get(source,'')
        if not allowed or urlsplit(url).scheme!='https' or not (host==allowed or host.endswith('.'+allowed)): continue
        try:
            stamp=parsedate_to_datetime(row['Published'])
            if stamp.tzinfo is None: continue
            stamp=stamp.astimezone(timezone.utc)
            age=(datetime.now(timezone.utc)-stamp).total_seconds()
            if not 0<=age<=7*86400: continue
        except (ValueError,TypeError,OverflowError): continue
        cats,score=classify(title,source)
        if cats:
            key=re.sub(r'[^a-z0-9]+',' ',title.lower()).strip()
            accepted.append((key,title,source,url,stamp.isoformat(),', '.join(cats),score))
    return accepted,errors,datetime.now(timezone.utc).isoformat()

@st.fragment(run_every=300)
def render_alerts():
    try:
        rows,errors,stamp=collect(2)
        with connect() as db:
            db.executemany('INSERT OR IGNORE INTO alerts(id,title,source,url,published,categories,score) VALUES(?,?,?,?,?,?,?)',rows)
            db.executemany('UPDATE alerts SET score=? WHERE id=?', [(analyze(t)['score'], k) for k,t in db.execute('SELECT id,title FROM alerts').fetchall()])
            unread=db.execute('SELECT COUNT(*) FROM alerts WHERE seen=0').fetchone()[0]
            with st.popover(f'🔔 Notifications ({unread})'):
                st.caption('Last feed check: '+datetime.fromisoformat(stamp).strftime('%Y-%m-%d %H:%M UTC')+' · all priorities · 5-minute refresh while connected')
                if errors: st.caption('Partial feed coverage: '+ '; '.join(errors))
                if st.button('Mark all read',key='market_alert_read'):
                    db.execute('UPDATE alerts SET seen=1')
                    db.commit()
                    st.rerun()
                selected=st.multiselect('Categories',list(CATEGORIES),default=list(CATEGORIES),key='market_alert_categories')
                items=db.execute('SELECT title,source,url,published,categories,score,seen FROM alerts ORDER BY published DESC LIMIT 200').fetchall()
                direction=st.selectbox('Market impact',['All']+LABELS,key='market_alert_direction')
                shown=0
                for title,source,url,published,cats,score,seen in items:
                    if not any(c in cats.split(', ') for c in selected): continue
                    analysis=analyze(title)
                    if direction!='All' and direction!=analysis['direction']: continue
                    shown+=1
                    label=analysis['direction']
                    reason=analysis['reason']
                    st.write(('● ' if not seen else '')+title)
                    st.caption(f"{label} · Impact {analysis['impact']}/100 · Confidence {analysis['confidence']}/100 · {analysis['assets']} · {cats} · {source} · {published}")
                    st.caption('Impact rationale: '+reason)
                    st.link_button('Read source',url)
                    st.caption('Technical confirmation: not verified for this event.')
                    st.divider()
                if not shown: st.info('No matching alerts retrieved; coverage may be incomplete.')
                st.caption('Publisher-domain checked, not independently fact-checked. Shared local read state; durable disk required across redeploys.')
    except Exception as exc:
        st.warning('News alerts unavailable: '+str(exc))
