"""Official Treasury daily yield ingestion. No API key or trading access."""
import csv
import datetime as dt
import io
import math
import time
from urllib.request import urlopen

SOURCE = "US_TREASURY"
def url(year):
    return f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv"

def ingest(store, *, now=None, fetch=None):
    now = int(time.time()) if now is None else int(now)
    day = dt.datetime.fromtimestamp(now,dt.timezone.utc)
    def download(uri):
        with urlopen(uri,timeout=20) as response:
            return response.read(2000000).decode("utf-8-sig")
    fetch = fetch or download
    counts = {}
    for series,column in (("treasury_2y","2 Yr"),("treasury_10y","10 Yr")):
        try:
            rows = list(csv.DictReader(io.StringIO(fetch(url(day.year)))))
            valid = []
            for row in rows:
                try:
                    date = dt.datetime.strptime(row["Date"],"%m/%d/%Y").replace(tzinfo=dt.timezone.utc)
                    observed = int(date.timestamp())
                    value = float(row[column])
                    if observed <= now and math.isfinite(value):
                        valid.append((observed,value))
                except (KeyError,ValueError,TypeError):
                    continue
            if not valid:
                raise ValueError("No valid Treasury observations")
            observed,value = max(valid)
            store.record(series,SOURCE,observed,value,"percent",now)
            counts[series] = "ok"
        except Exception as exc:
            store.failure(series,SOURCE,str(exc),now)
            counts[series] = "unavailable"
    return counts
