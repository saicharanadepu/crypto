"""Read-only Binance USDT-M perpetual market intelligence."""
import math
import time
import requests
import streamlit as st

BASE = "https://fapi.binance.com"

@st.cache_data(ttl=60, max_entries=128, show_spinner=False)
def snapshot(symbol):
    symbol = symbol.upper()
    if not symbol.endswith("USDT") or not symbol.isalnum():
        raise ValueError("Expected USDT futures symbol")
    result = {"symbol": symbol, "market": "BINANCE_USDT_M_PERPETUAL", "funding_rate": None,
              "next_funding_time": None, "open_interest": None, "mark_price": None, "errors": {}}
    for endpoint, fields in (
        ("premiumIndex", {"lastFundingRate":"funding_rate", "nextFundingTime":"next_funding_time", "markPrice":"mark_price"}),
        ("openInterest", {"openInterest":"open_interest"}),
    ):
        try:
            response = requests.get(BASE+"/fapi/v1/"+endpoint, params={"symbol":symbol}, timeout=5)
            response.raise_for_status()
            data = response.json()
            if data.get("symbol") != symbol or abs(time.time()*1000-float(data["time"]))>120000:
                raise ValueError("Stale or mismatched response")
            values = {dest:float(data[key]) for key,dest in fields.items()}
            if not all(math.isfinite(v) for v in values.values()):
                raise ValueError("Invalid numeric data")
            if values.get("mark_price",1)<=0 or values.get("open_interest",0)<0:
                raise ValueError("Invalid market values")
            result.update(values)
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            result["errors"][endpoint] = type(exc).__name__
    if result["open_interest"] is not None and result["mark_price"] is not None:
        result["open_interest_notional_estimate"] = result["open_interest"]*result["mark_price"]
    return result
