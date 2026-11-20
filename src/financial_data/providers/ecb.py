"""ECB SDMX CSV data for a single fully specified series key."""

import csv
from io import StringIO
import re
from urllib.parse import quote, urlencode


def _date(period):
    # A period label maps to its first calendar day, not a publication date.
    if re.fullmatch(r"\d{4}", period):
        return period + "-01-01"
    if re.fullmatch(r"\d{4}-\d{2}", period):
        return period + "-01"
    m = re.fullmatch(r"(\d{4})-Q([1-4])", period)
    if m:
        return f"{m[1]}-{1 + (int(m[2]) - 1) * 3:02d}-01"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", period):
        return period
    raise ValueError(f"Unsupported ECB period: {period}")


def fetch(code, start, request):
    dataset, sep, key = code.partition("/")
    if not sep or not re.fullmatch(r"[A-Za-z0-9_]+", dataset) or not re.fullmatch(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+", key):
        raise ValueError("ECB code must be a dataset/full.series.key without wildcards")
    params = {"format": "csvdata"}
    if start:
        params["startPeriod"] = start
    url = f"https://data-api.ecb.europa.eu/service/data/{quote(dataset)}/{quote(key)}?{urlencode(params)}"
    rows = list(csv.DictReader(StringIO(request(url).decode("utf-8-sig"))))
    if not rows:
        raise ValueError("ECB returned no observations; definition could not be checked")
    expected = dataset + "." + key
    if any(row["KEY"] != expected for row in rows):
        raise ValueError("ECB returned a different or multiple series")
    frequency, unit = rows[0]["FREQ"], rows[0]["UNIT"]
    if any(row["FREQ"] != frequency or row["UNIT"] != unit for row in rows):
        raise ValueError("ECB frequency or unit changes within the response")
    observations = []
    for row in rows:
        multiplier = int(row["UNIT_MULT"] or "0")
        value = row["OBS_VALUE"]
        observations.append({"observation_date": _date(row["TIME_PERIOD"]),
                             "value": float(value) * 10 ** multiplier if value else None,
                             "status": row["OBS_STATUS"] or None})
    return {"frequency": frequency, "unit": unit, "observations": observations}
