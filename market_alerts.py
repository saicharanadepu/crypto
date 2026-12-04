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
HOSTS = {'CoinDesk':'coindesk.com','Cointelegraph':'cointelegraph.com','Decrypt':'decrypt.co','CryptoSlate':'cryptoslate.com','Federal Reserve':'federalreserve.gov','BLS':'bls.gov','BEA':'bea.gov','SEC':'sec.gov'}
POS = ('rate cut','rate cuts','etf inflows','institutional buying','inflation below expectations','exchange outflows')
NEG = ('rate hike','rate hikes','etf outflows','inflation above expectations','exchange inflows','security breach','exploit','hacked')
def classify(title, source):
    t=title.lower()
    cats=[k for k,v in CATEGORIES.items() if re.search(v,t)]
    official={'Federal Reserve':'Federal Reserve','BLS':'US economic news','BEA':'US economic news','SEC':'Crypto regulations'}
    if source in official and official[source] not in cats: cats.append(official[source])
    # Avoid assigning direction to speculative or negated headlines.
    if re.search(r'\b(not|no|could|may|might|rumor|rumour|expected|whether)\b|\?',t): return cats,0
    p=any(x in t for x in POS); n=any(x in t for x in NEG)
    return cats,60 if p and not n else -60 if n and not p else 0

def connect():
    path=Path(os.environ.get('NEWS_ALERT_DB','data/news_alerts.sqlite3'))
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=10)
    db.execute('CREATE TABLE IF NOT EXISTS alerts (id TEXT PRIMARY KEY, title TEXT, source TEXT, url TEXT, published TEXT, categories TEXT, score INTEGER, seen INTEGER DEFAULT 0)')
    return db

@st.cache_data(ttl=300,show_spinner=False)
def collect():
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
        rows,errors,stamp=collect()
        with connect() as db:
            db.executemany('INSERT OR IGNORE INTO alerts(id,title,source,url,published,categories,score) VALUES(?,?,?,?,?,?,?)',rows)
            unread=db.execute('SELECT COUNT(*) FROM alerts WHERE seen=0').fetchone()[0]
            with st.popover(f'🔔 Notifications ({unread})'):
                st.caption('Last feed check UTC: '+stamp+' · all priorities · 5-minute refresh while connected')
                if errors: st.warning('Partial feed coverage: '+ '; '.join(errors))
                if st.button('Mark all read',key='market_alert_read'):
                    db.execute('UPDATE alerts SET seen=1')
                    db.commit()
                    st.rerun()
                selected=st.multiselect('Categories',list(CATEGORIES),default=list(CATEGORIES),key='market_alert_categories')
                items=db.execute('SELECT title,source,url,published,categories,score,seen FROM alerts ORDER BY published DESC LIMIT 200').fetchall()
                shown=0
                for title,source,url,published,cats,score,seen in items:
                    if not any(c in cats.split(', ') for c in selected): continue
                    shown+=1
                    label='Potentially bullish' if score>0 else 'Potentially bearish' if score<0 else 'Neutral / uncertain'
                    st.write(('● ' if not seen else '')+title)
                    st.caption(f'{label} ({score:+d}) · {cats} · {source} · {published}')
                    st.link_button('Read source',url)
                    st.caption('Technical confirmation: not verified for this event.')
                    st.divider()
                if not shown: st.info('No matching alerts retrieved; coverage may be incomplete.')
                st.caption('Publisher-domain checked, not independently fact-checked. Shared local read state; durable disk required across redeploys.')
    except Exception as exc:
        st.warning('News alerts unavailable: '+str(exc))
