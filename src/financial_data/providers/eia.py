"""EIA API v2 seriesid endpoint for series with explicit value and units fields."""

import json
import os
import re
from urllib.parse import quote, urlencode

from .ecb import _date


def fetch(code, start, request):
    if not isinstance(code, str) or not re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)+", code):
        raise ValueError("Invalid EIA series identifier")
    key = os.environ.get("EIA_API_KEY")
    if not key:
        raise ValueError("EIA_API_KEY is required")
    rows, offset, expected, definition, unit, frequency = [], 0, None, None, None, None
    while True:
        url = "https://api.eia.gov/v2/seriesid/" + quote(code, safe=".") + "?" + urlencode({"api_key": key, "offset": offset, "length": 5000})
        payload = json.loads(request(url))
        response, query = payload.get("response"), payload.get("request")
        if not isinstance(response, dict) or not isinstance(query, dict) or not isinstance(response.get("data"), list):
            raise ValueError("EIA returned an error or invalid response")
        batch, total = response["data"], int(response["total"])
        f = {"daily": "D", "weekly": "W", "monthly": "M", "quarterly": "Q", "annual": "A"}.get(response.get("frequency"))
        params = query.get("params", {})
        identity = {"route": query.get("route"), "facets": params.get("facets"), "data": params.get("data")}
        if query.get("command") != "/v2/seriesid/" + code or not f or not identity["route"] or not identity["facets"] or identity["data"] != ["value"]:
            raise ValueError("Unsupported or ambiguous EIA series definition")
        if (expected is not None and (total != expected or f != frequency or identity != definition)) or (not batch and offset < total):
            raise ValueError("Inconsistent or incomplete EIA pagination")
        expected, frequency, definition = total, f, identity
        for item in batch:
            if any(name in item and item[name] not in values for name, values in identity["facets"].items()):
                raise ValueError("EIA returned a different series")
            source_unit = item.get("units")
            if not source_unit or "value" not in item:
                raise ValueError("EIA series must provide value and units")
            if unit is not None and unit != source_unit:
                raise ValueError("EIA unit changes within the response")
            unit = source_unit
            day = _date(item["period"])
            value = item["value"]
            if value is not None:
                value = float(value)
            if not start or day >= start:
                rows.append({"observation_date": day, "value": value, "status": None})
        offset += len(batch)
        if offset >= total:
            break
    if offset != expected or unit is None:
        raise ValueError("EIA returned an empty or incomplete series")
    return {"frequency": frequency, "unit": unit, "definition": definition, "observations": rows}
