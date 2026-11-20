"""Alpha Vantage raw daily equity prices (no adjusted prices or actions)."""

import json
import os
from urllib.parse import urlencode


def fetch(code, full, request):
    key = os.environ.get("ALPHA_VANTAGE_API_KEY")
    if not key:
        raise ValueError("ALPHA_VANTAGE_API_KEY is required")
    params = {"function": "TIME_SERIES_DAILY", "symbol": code, "outputsize": "full" if full else "compact", "apikey": key}
    data = json.loads(request("https://www.alphavantage.co/query?" + urlencode(params)))
    if "Time Series (Daily)" not in data:
        raise ValueError("Alpha Vantage returned an error, quota notice, or insufficient entitlement")
    meta = data["Meta Data"]
    if meta["2. Symbol"].upper() != code.upper():
        raise ValueError("Alpha Vantage returned a different symbol")
    prices = []
    for date, row in data["Time Series (Daily)"].items():
        prices.append({"session_date": date, "open": float(row["1. open"]), "high": float(row["2. high"]),
                       "low": float(row["3. low"]), "close": float(row["4. close"]),
                       "volume": float(row["5. volume"]), "adjusted_close": None, "quality": None})
    return {"prices": prices}
