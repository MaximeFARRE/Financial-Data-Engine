"""Frankfurter v2: ECB reference rates quoted against one euro."""

from datetime import date
import json
import math
import re
from urllib.parse import urlencode


def fetch(code, start, request):
    match = re.fullmatch(r"ECB/EUR/([A-Z]{3})", code)
    if not match or match[1] == "EUR":
        raise ValueError("Frankfurter code must be ECB/EUR/QUOTE")
    quote = match[1]
    since = start or "1999-01-04"
    since = date.fromisoformat(since).isoformat()
    params = urlencode({"base": "EUR", "quotes": quote, "from": since})
    url = "https://api.frankfurter.dev/v2/providers/ecb/rates?" + params
    data = json.loads(request(url))
    if not isinstance(data, list):
        raise ValueError("Frankfurter returned an error or invalid response")
    if not data:
        raise ValueError("Frankfurter returned no observations")
    rows = []
    for item in data:
        if item.get("base") != "EUR" or item.get("quote") != quote:
            raise ValueError("Frankfurter returned a different currency pair")
        day = date.fromisoformat(item["date"]).isoformat()
        value = item["rate"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise ValueError("Invalid Frankfurter exchange rate")
        # The service can return a prior observation for the requested start date.
        if day >= since:
            rows.append({"observation_date": day, "value": value, "status": None})
    return {"frequency": "D", "unit": f"{quote} per EUR", "observations": rows}
