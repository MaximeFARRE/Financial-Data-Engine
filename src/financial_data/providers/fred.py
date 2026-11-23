"""FRED current observations; no database or historical vintage assumptions."""

import json
import os
from urllib.parse import urlencode


def search(query, limit, offset, request):
    """Return one page of FRED catalog metadata without downloading observations."""
    key = os.environ.get("FRED_API_KEY")
    if not key:
        raise ValueError("FRED_API_KEY is required")
    params = {"search_text": query, "api_key": key, "file_type": "json",
              "limit": limit, "offset": offset}
    data = json.loads(request("https://api.stlouisfed.org/fred/series/search?" + urlencode(params)))
    if not isinstance(data.get("seriess"), list) or "count" not in data:
        raise ValueError("Invalid FRED search response")
    return {"count": int(data["count"]), "offset": offset, "series": data["seriess"]}


def fetch(code, start, request):
    key = os.environ.get("FRED_API_KEY")
    if not key:
        raise ValueError("FRED_API_KEY is required")
    base = "https://api.stlouisfed.org/fred/"
    common = {"series_id": code, "api_key": key, "file_type": "json"}
    def load(endpoint, params):
        return json.loads(request(base + endpoint + "?" + urlencode(params)))
    data = load("series", common)
    items = data["seriess"]
    if len(items) != 1 or items[0]["id"] != code:
        raise ValueError("FRED returned an unexpected series")
    meta = items[0]
    rows = []
    offset = 0
    while True:
        params = {**common, "limit": 100000, "offset": offset}
        if start:
            params["observation_start"] = start
        page = load("series/observations", params)
        batch = page["observations"]
        rows.extend({"observation_date": item["date"], "value": None if item["value"] == "." else float(item["value"]), "status": None} for item in batch)
        offset += len(batch)
        if offset >= int(page["count"]):
            break
        if not batch:
            raise ValueError("FRED returned an incomplete page")
    return {"frequency": meta["frequency_short"], "unit": meta["units"], "observations": rows}


def fetch_vintage(code, as_of, request):
    """Retrieve an entire official FRED real-time snapshot for one date."""
    key = os.environ.get("FRED_API_KEY")
    if not key:
        raise ValueError("FRED_API_KEY is required")
    common = {"series_id": code, "api_key": key, "file_type": "json",
              "realtime_start": as_of, "realtime_end": as_of}
    base = "https://api.stlouisfed.org/fred/"
    def load(endpoint, params):
        return json.loads(request(base + endpoint + "?" + urlencode(params)))
    items = load("series", common)["seriess"]
    if len(items) != 1 or items[0]["id"] != code:
        raise ValueError("FRED returned an unexpected series")
    rows, offset = [], 0
    while True:
        page = load("series/observations", {**common, "limit": 100000, "offset": offset})
        batch = page["observations"]
        rows.extend({"observation_date": item["date"], "value": None if item["value"] == "." else float(item["value"])} for item in batch)
        offset += len(batch)
        if offset >= int(page["count"]):
            break
        if not batch:
            raise ValueError("FRED returned an incomplete vintage page")
    return {"frequency": items[0]["frequency_short"], "unit": items[0]["units"], "observations": rows}
