from datetime import datetime,timezone
from event_calendar import parse_bls,upcoming

def test_calendar():
    raw="BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Consumer Price Index\nDTSTART;TZID=America/New_York:20261210T083000\nEND:VEVENT\nEND:VCALENDAR"
    rows=parse_bls(raw)
    assert len(rows)==1
    assert rows[0]["date"]=="2026-12-10T13:30:00+00:00"
    now=datetime(2026,12,7,tzinfo=timezone.utc)
    assert len(upcoming(rows+rows,now,7))==1
    assert not upcoming(rows,now,1)
    assert not upcoming(rows,datetime(2026,12,11,tzinfo=timezone.utc),7)
def test_bad_source():
    assert not upcoming([dict(date="2026-12-10T13:30:00+00:00",asset="BTC",title="Test",source="http://example.com")],datetime(2026,12,7,tzinfo=timezone.utc),7)

def test_public_unlocks():
    from event_calendar import public_unlocks
    e=dict(sym="ABC",slug="abc",date="2026-12-10T12:00:00Z")
    assert len(public_unlocks({"events":[e]}))==1
    assert not public_unlocks({"events":[dict(e,date_unconfirmed=True)]})
    assert not public_unlocks({"events":[dict(e,date="2026-12-10")]})
def test_fed():
    from event_calendar import parse_fed
    rows=parse_fed("<h2>2026 FOMC Meetings</h2><div>December</div><div>8-9</div>")
    assert len(rows)==1
    assert rows[0]["date"].startswith("2026-12-09")
