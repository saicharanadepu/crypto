import json
from datetime import datetime, timezone
from pathlib import Path
from event_calendar import load

def main():
    rows, health = load()
    path = Path(__file__).parent / "data" / "event_calendar.json"
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"timestamp":datetime.now(timezone.utc).isoformat(),"events":rows,"health":health},ensure_ascii=False,allow_nan=False))
    tmp.replace(path)

if __name__ == "__main__":
    main()
