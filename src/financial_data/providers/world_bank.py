"""World Bank Indicators API: one country, one annual indicator."""

import json
import re
from urllib.parse import urlencode


def fetch(code, start, request):
    parts = code.split("/")
    if len(parts) != 2 or not re.fullmatch(r"[A-Z]{3}", parts[0]) or not re.fullmatch(r"[A-Z0-9_.]+", parts[1]):
        raise ValueError("World Bank code must be ISO3/INDICATOR")
    country, indicator = parts
    root = "https://api.worldbank.org/v2"
    meta = json.loads(request(f"{root}/indicator/{indicator}?format=json"))
    if not isinstance(meta, list) or len(meta) != 2 or not meta[1] or len(meta[1]) != 1 or meta[1][0]["id"] != indicator:
        raise ValueError("World Bank returned invalid indicator metadata")
    item = meta[1][0]
    definition = {"indicator": indicator, "name": item["name"], "source_id": item["source"]["id"], "source_name": item["source"]["value"], "source_unit": item.get("unit") or ""}
    rows, page, expected_total, received = [], 1, None, 0
    while True:
        params = urlencode({"format": "json", "per_page": 1000, "page": page})
        payload = json.loads(request(f"{root}/country/{country}/indicator/{indicator}?{params}"))
        if not isinstance(payload, list) or len(payload) != 2 or not isinstance(payload[0], dict) or not isinstance(payload[1], list):
            raise ValueError("World Bank returned an error or invalid data")
        header, batch = payload
        total, pages = int(header["total"]), int(header["pages"])
        if int(header["page"]) != page or pages < page or (expected_total is not None and total != expected_total):
            raise ValueError("Inconsistent World Bank pagination")
        if str(header.get("sourceid")) != str(definition["source_id"]):
            raise ValueError("World Bank data source differs from indicator metadata")
        expected_total = total
        received += len(batch)
        for row in batch:
            if row["countryiso3code"] != country or row["indicator"]["id"] != indicator:
                raise ValueError("World Bank returned a different country or indicator")
            year = row["date"]
            if not re.fullmatch(r"\d{4}", year):
                raise ValueError("Only annual World Bank observations are supported")
            day = year + "-01-01"
            if not start or day >= start:
                rows.append({"observation_date": day, "value": row["value"], "status": row.get("obs_status") or None})
        if page >= pages:
            break
        if not batch:
            raise ValueError("Incomplete World Bank page")
        page += 1
    # Count before filtering, including missing values.
    if received != expected_total:
        raise ValueError("Incomplete World Bank response")
    return {"frequency": "A", "definition": definition, "observations": rows}
