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


def fetch_public(code, start, request):
    """Read the public FRED table metadata and untransformed graph CSV."""
    import csv
    from datetime import date
    from html import unescape
    from io import StringIO
    import re

    if not isinstance(code, str) or not re.fullmatch(r'[A-Za-z0-9_]+', code):
        raise ValueError('Invalid FRED series code')
    page = request('https://fred.stlouisfed.org/data/' + code).decode('utf-8')
    match = re.search(r'<table\b[^>]*aria-label="metadata\s*-\s*[^\"]*"[^>]*>(.*?)</table>', page, re.S | re.I)
    if not match:
        raise ValueError('FRED metadata table missing')
    pairs = re.findall(r'<th\b[^>]*>(.*?)</th>\s*<td\b[^>]*>(.*?)</td>', match.group(1), re.S | re.I)
    clean = lambda s: unescape(re.sub(r'<[^>]*>', '', s)).strip()
    meta = {clean(key): clean(value) for key, value in pairs}
    if meta.get('Series ID') != code:
        raise ValueError('FRED returned a different series')
    frequency = {'Daily': 'D', 'Weekly': 'W', 'Monthly': 'M', 'Quarterly': 'Q', 'Annual': 'A', 'Semiannual': 'SA'}.get(meta.get('Frequency', '').split(',')[0])
    if not frequency or not all(meta.get(key) for key in ('Title', 'Source', 'Units', 'Seasonal Adjustment')):
        raise ValueError('Incomplete or unsupported FRED metadata')
    content = request('https://fred.stlouisfed.org/graph/fredgraph.csv?' + urlencode({'id': code})).decode('utf-8-sig')
    reader = csv.DictReader(StringIO(content))
    if reader.fieldnames != ['observation_date', code]:
        raise ValueError('FRED CSV columns do not match the requested series')
    rows = []
    for item in reader:
        day, value = item['observation_date'], item[code]
        date.fromisoformat(day)
        if value is None or item.get(None):
            raise ValueError('Invalid FRED CSV row')
        if not start or day >= start:
            rows.append({'observation_date': day, 'value': None if value in ('', '.') else float(value), 'status': None})
    definition = {'title': meta['Title'], 'source': meta['Source'], 'seasonal_adjustment': meta['Seasonal Adjustment'], 'source_frequency': meta['Frequency']}
    return {'frequency': frequency, 'unit': meta['Units'], 'definition': definition, 'observations': rows}
