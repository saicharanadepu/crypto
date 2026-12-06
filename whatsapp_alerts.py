"""Meta WhatsApp transport; disabled by default. No trade execution."""
import os
import re
import sqlite3
import requests

def send_alert(event_id, fields, db_path):
    if os.getenv("WHATSAPP_ENABLED") != "true" or os.getenv("SIGNAL_ENGINE_VALIDATED") != "true":
        return "disabled"
    token, sender, recipient, version, template = (os.environ[k] for k in (
        "WHATSAPP_TOKEN", "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_RECIPIENT",
        "WHATSAPP_GRAPH_VERSION", "WHATSAPP_TEMPLATE"))
    if not re.fullmatch(r"v\d+\.\d+", version) or not sender.isdigit() or not recipient.isdigit():
        raise ValueError("Invalid WhatsApp configuration")
    with sqlite3.connect(db_path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS whatsapp_alerts (event_id TEXT PRIMARY KEY, status TEXT NOT NULL)")
        result = db.execute("INSERT OR IGNORE INTO whatsapp_alerts VALUES (?, 'pending')", (event_id,))
        if result.rowcount != 1:
            return "duplicate_or_pending"
    payload = {"messaging_product": "whatsapp", "to": recipient, "type": "template",
               "template": {"name": template, "language": {"code": "en_US"},
                            "components": [{"type": "body", "parameters": [
                                {"type": "text", "text": str(field)} for field in fields]}]}}
    try:
        response = requests.post(f"https://graph.facebook.com/{version}/{sender}/messages",
                                 headers={"Authorization": f"Bearer {token}"}, json=payload, timeout=20)
        response.raise_for_status()
        message_id = response.json()["messages"][0]["id"]
    except (requests.RequestException, ValueError, KeyError, IndexError):
        # Ambiguous delivery must be reconciled manually, never blindly retried.
        return "pending_review"
    with sqlite3.connect(db_path) as db:
        db.execute("UPDATE whatsapp_alerts SET status=? WHERE event_id=?", ("accepted:"+message_id, event_id))
    return "accepted"
