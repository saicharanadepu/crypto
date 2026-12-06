"""Validate structured evidence without asserting that claims are true."""
import json
from urllib.parse import urlsplit

KINDS = {"news", "institutional_disclosure", "etf_flow", "whale_activity", "wallet_attribution"}

def encode(value):
    if not isinstance(value, dict) or value.get("kind") not in KINDS:
        raise ValueError("Unsupported evidence kind")
    for field in ("source_url", "subject", "claim"):
        if not isinstance(value.get(field), str) or not value[field].strip():
            raise ValueError("Missing evidence provenance: " + field)
    url = urlsplit(value["source_url"])
    if url.scheme != "https" or not url.hostname or url.username or url.password:
        raise ValueError("Expected HTTPS evidence URL")
    if value["kind"] == "wallet_attribution" and value.get("attribution_status") not in {"suspected", "unknown", "documented_claim"}:
        raise ValueError("Wallet attribution must retain uncertainty")
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))
