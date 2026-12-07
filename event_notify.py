import hashlib,json,os
from pathlib import Path
from datetime import datetime,timezone
from urllib.parse import urlsplit
import requests
from event_calendar import upcoming

def main():
    path=Path("data/event_notifications.json")
    sent=json.loads(path.read_text()) if path.exists() else {}
    snapshot=json.loads(Path("data/event_calendar.json").read_text())
    rows=upcoming(snapshot["events"],datetime.now(timezone.utc),30)
    url=os.environ.get("DISCORD_WEBHOOK_URL","").strip()
    p=urlsplit(url)
    if p.scheme!="https" or p.hostname!="discord.com" or not p.path.startswith("/api/webhooks/"):
        raise SystemExit("Missing or invalid Discord webhook configuration")
    for row in rows:
        if row["category"] not in ("ETF launch","ETF regulatory","Regulatory","Regulatory hearing"): continue
        key=hashlib.sha256(json.dumps([row["date"],row["title"].casefold(),row["category"]]).encode()).hexdigest()
        if key in sent: continue
        msg=f'Upcoming event | {row["category"]}\n{row["title"]}\nDate: {row["date"][:10]} (UTC date)\nAssets: {row["asset"]}\n{row["precision"]}\n{row["source"]}\nNot a trading signal.'
        try:
            response=requests.post(url,json={"content":msg[:1900],"allowed_mentions":{"parse":[]}},timeout=15,allow_redirects=False)
        except requests.RequestException:
            print("Discord delivery network failure");break
        if not 200<=response.status_code<300:
            print("Discord delivery failed:",response.status_code);break
        sent[key]=datetime.now(timezone.utc).isoformat()
        path.write_text(json.dumps(sent,indent=2))
    else:
        print("Event notification scan complete")
        return
    raise SystemExit(1)

if __name__=="__main__": main()
