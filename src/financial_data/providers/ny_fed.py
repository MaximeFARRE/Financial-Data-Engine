"""New York Fed reference rates; dates are effective dates, not publication dates."""

from datetime import date
import json
from urllib.parse import urlencode

_GROUP = {"SOFR": "secured", "TGCR": "secured", "BGCR": "secured", "EFFR": "unsecured", "OBFR": "unsecured", "SOFRAI": "secured"}
_DETAIL_FIELDS = {"percentPercentile1", "percentPercentile25", "percentPercentile75", "percentPercentile99", "volumeInBillions"}
_EFFR_FIELDS = {"targetRateFrom", "targetRateTo", "intraDayLow", "intraDayHigh", "stdDeviation"}
_AVERAGE_FIELDS = {"average30day", "average90day", "average180day", "index"}


def definition(code):
    base, separator, field = code.partition(".")
    allowed = _AVERAGE_FIELDS if base == "SOFRAI" else _DETAIL_FIELDS | (_EFFR_FIELDS if base == "EFFR" else set())
    if base not in _GROUP or (separator and field not in allowed) or (base == "SOFRAI" and not separator):
        raise ValueError("Unsupported New York Fed reference rate field")
    field = field if separator else "percentRate"
    if field == "volumeInBillions":
        return base, field, "USD billions", "transaction volume"
    if field == "index":
        return base, field, "index", "compounded SOFR index"
    return base, field, "percent per annum", "reference rate"


def fetch(code, start, request):
    base, field, unit, _ = definition(code)
    params = urlencode({"startDate": start or "1900-01-01", "endDate": date.today().isoformat()})
    url = f"https://markets.newyorkfed.org/api/rates/{_GROUP[base]}/{base.lower()}/search.json?{params}"
    data = json.loads(request(url))
    if not isinstance(data, dict) or not isinstance(data.get("refRates"), list):
        raise ValueError("New York Fed returned an invalid response")
    rows = []
    for item in data["refRates"]:
        if item.get("type") != base:
            raise ValueError("New York Fed returned a different rate")
        day = date.fromisoformat(item["effectiveDate"]).isoformat()
        if field not in item:
            continue
        value = item[field]
        if value == "NA":
            value = None
        if isinstance(value, bool) or (value is not None and not isinstance(value, (int, float))):
            raise ValueError("Invalid New York Fed rate")
        flag = item.get("revisionIndicator") or None
        footnote = item.get("footnoteId")
        status = json.dumps({"revision": flag, "footnote": footnote}, sort_keys=True) if flag or footnote is not None else None
        rows.append({"observation_date": day, "value": value, "status": status})
    return {"frequency": "D", "unit": unit, "observations": rows}
