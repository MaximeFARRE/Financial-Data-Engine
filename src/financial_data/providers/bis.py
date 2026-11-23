"""BIS SDMX CSV: one fully specified series, preserving source units and status."""

import csv
from io import StringIO
import re
from urllib.parse import quote, urlencode

from .ecb import _date


def fetch(code, start, request):
    flow, sep, key = code.partition("/")
    if not sep or not re.fullmatch(r"BIS,[A-Za-z0-9_]+,[0-9.]+", flow) or not re.fullmatch(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+", key):
        raise ValueError("BIS code must contain a versioned flow and a fully specified series key")
    params = {"format": "csv"}
    if start:
        params["startPeriod"] = start
    url = "https://stats.bis.org/api/v1/data/" + quote(flow, safe=",") + "/" + quote(key, safe=".") + "?" + urlencode(params)
    reader = csv.DictReader(StringIO(request(url).decode("utf-8-sig")))
    rows = list(reader)
    parts = key.split(".")
    if not rows or not reader.fieldnames or not {"FREQ", "UNIT_MEASURE", "UNIT_MULT", "TIME_PERIOD", "OBS_VALUE", "OBS_STATUS"}.issubset(reader.fieldnames):
        raise ValueError("BIS returned no observations or invalid CSV")
    dimensions = reader.fieldnames[:len(parts)]
    if dimensions[0] != "FREQ" or any([row[col] for col in dimensions] != parts for row in rows):
        raise ValueError("BIS returned multiple or unexpected series")
    unit, frequency = rows[0]["UNIT_MEASURE"], rows[0]["FREQ"]
    if not unit or any(row["UNIT_MEASURE"] != unit or row["FREQ"] != frequency for row in rows):
        raise ValueError("BIS unit or frequency changes within the response")
    observations = []
    for row in rows:
        value = row["OBS_VALUE"]
        observations.append({"observation_date": _date(row["TIME_PERIOD"]),
                             "value": float(value) * 10 ** int(row["UNIT_MULT"] or "0") if value else None,
                             "status": row["OBS_STATUS"] or None})
    return {"frequency": frequency, "unit": unit, "observations": observations}
