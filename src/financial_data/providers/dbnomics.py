"""Read one explicitly identified macro series from the DBnomics API."""

import json
import re
from urllib.parse import quote, urlencode


_FREQUENCIES = {"daily": "D", "monthly": "M", "quarterly": "Q", "annual": "A"}


def discover(provider, dataset, query, limit, offset, request):
    if any(not re.fullmatch(r"[A-Za-z0-9_.@-]+", value) for value in (provider, dataset)):
        raise ValueError("Invalid DBnomics provider or dataset")
    params = {"limit": limit, "offset": offset, "observations": 0}
    if query:
        params["q"] = query
    url = "https://api.db.nomics.world/v22/series/" + quote(provider, safe="") + "/" + quote(dataset, safe="") + "?" + urlencode(params)
    payload = json.loads(request(url))
    result = payload.get("series")
    if not isinstance(result, dict) or not isinstance(result.get("docs"), list) or "num_found" not in result:
        raise ValueError("Invalid DBnomics catalog response")
    for item in result["docs"]:
        if item.get("provider_code") != provider or item.get("dataset_code") != dataset:
            raise ValueError("DBnomics returned a different dataset")
    return {"count": result["num_found"], "offset": offset, "series": result["docs"]}


def fetch(code, start, request):
    parts = code.split("/")
    if len(parts) != 3 or any(not re.fullmatch(r"[A-Za-z0-9_.@-]+", part) for part in parts):
        raise ValueError("DBnomics code must be PROVIDER/DATASET/SERIES")
    url = "https://api.db.nomics.world/v22/series/" + "/".join(quote(part, safe="") for part in parts) + "?observations=1"
    payload = json.loads(request(url))
    result = payload["series"]
    if result["num_found"] != 1 or len(result["docs"]) != 1:
        raise ValueError("DBnomics did not return exactly one series")
    item = result["docs"][0]
    if [item["provider_code"], item["dataset_code"], item["series_code"]] != parts:
        raise ValueError("DBnomics returned a different series")
    frequency = _FREQUENCIES.get(item["@frequency"])
    if frequency is None:
        raise ValueError("Unsupported DBnomics frequency")
    periods, days, values = item["period"], item["period_start_day"], item["value"]
    if len(periods) != len(days) or len(days) != len(values):
        raise ValueError("DBnomics observation arrays differ in length")
    rows = []
    for period, day, value in zip(periods, days, values):
        # Reject formats whose period-to-date representation has not been verified.
        pattern = {"D": r"\d{4}-\d{2}-\d{2}", "M": r"\d{4}-\d{2}",
                   "Q": r"\d{4}-Q[1-4]", "A": r"\d{4}"}[frequency]
        if not re.fullmatch(pattern, period):
            raise ValueError("Unsupported DBnomics period format")
        if frequency == "D":
            expected = period
        elif frequency == "M":
            expected = period + "-01"
        elif frequency == "Q":
            expected = f"{period[:4]}-{1 + (int(period[-1]) - 1) * 3:02d}-01"
        else:
            expected = period + "-01-01"
        if day != expected:
            raise ValueError("DBnomics period and start date disagree")
        if start and day < start:
            continue
        if value is None or value == "NA":
            number = None
        elif isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("Unsupported DBnomics observation value")
        else:
            number = value
        rows.append({"observation_date": day, "value": number, "status": None})
    definition = {"dimensions": item.get("dimensions"), "attributes": item.get("observations_attributes")}
    return {"frequency": frequency, "definition": definition, "observations": rows}
