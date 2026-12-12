"""Deutsche Bundesbank SDMX CSV: single fully specified time series."""

import csv
from io import StringIO
import re
from urllib.parse import quote, urlencode

from .ecb import _date


def fetch(code, start, request):
    flow, sep, key = code.partition("/")
    if not sep or not re.fullmatch(r"[A-Za-z0-9_]+", flow) or not re.fullmatch(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+", key):
        raise ValueError("Bundesbank code must be FLOW/full.series.key without wildcards")
    params = {"format": "csv"}
    if start:
        params["startPeriod"] = start
    url = f"https://api.statistiken.bundesbank.de/rest/data/{quote(flow)}/{quote(key, safe='.')}?{urlencode(params)}"
    raw = request(url).decode("utf-8-sig")
    rows = list(csv.reader(StringIO(raw), delimiter=";"))
    expected_key = f"{flow}.{key}"
    if len(rows) < 2 or len(rows[0]) < 2 or rows[0][1].strip() != expected_key:
        raise ValueError("Bundesbank returned an unexpected or empty series")
    title = rows[1][1].strip() if len(rows[1]) > 1 else ""
    frequency = key.split(".")[0]
    if frequency not in ("D", "M", "Q", "A"):
        raise ValueError(f"Unsupported Bundesbank frequency: {frequency}")
    unit = "percent per annum"
    observations = []
    for row in rows[2:]:
        if not row or not row[0].strip():
            continue
        period = row[0].strip()
        if not re.match(r"^\d{4}(?:-\d{2}(?:-\d{2})?|-Q[1-4])?$", period):
            if period.lower() == "unit":
                unit_raw = row[1].strip() if len(row) > 1 else ""
                if unit_raw:
                    unit = unit_raw
            continue
        day = _date(period)
        raw_val = row[1].strip() if len(row) > 1 else ""
        flag = row[2].strip() if len(row) > 2 else ""
        if raw_val in ("", ".", "-"):
            val = None
        else:
            val = float(raw_val.replace(",", "."))
        observations.append({"observation_date": day, "value": val, "status": flag or None})
    if not observations:
        raise ValueError("Bundesbank returned no observations")
    return {
        "frequency": frequency,
        "unit": unit,
        "definition": {"series_key": expected_key, "title": title},
        "observations": observations,
    }
