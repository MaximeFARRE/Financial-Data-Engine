"""Bank of England Interactive Statistical Database (IADB) public CSV rates and Gilt yields."""

import csv
from datetime import date, datetime
from io import StringIO
from urllib.parse import urlencode

SERIES = {
    "IUDBEDR": ("Bank of England Official Bank Rate", "percent per annum", "policy rate"),
    "IUDSOIA": ("Bank of England Daily SONIA Rate", "percent per annum", "overnight reference rate"),
    "IUDSNPY": ("UK Gilt 5-Year Nominal Par Yield", "percent per annum", "sovereign par yield"),
    "IUDMNPY": ("UK Gilt 10-Year Nominal Par Yield", "percent per annum", "sovereign par yield"),
    "IUDLNPY": ("UK Gilt 20-Year Nominal Par Yield", "percent per annum", "sovereign par yield"),
    "IUDSNZC": ("UK Gilt 5-Year Nominal Zero Coupon Yield", "percent per annum", "sovereign zero-coupon yield"),
    "IUDMNZC": ("UK Gilt 10-Year Nominal Zero Coupon Yield", "percent per annum", "sovereign zero-coupon yield"),
    "IUDLNZC": ("UK Gilt 20-Year Nominal Zero Coupon Yield", "percent per annum", "sovereign zero-coupon yield"),
}

_BASE = "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp"


def _boe_date(day):
    return day.strftime("%d/%b/%Y")


def fetch(code, start, request):
    if not isinstance(code, str) or code not in SERIES:
        raise ValueError("Unsupported Bank of England series code")
    first = date.fromisoformat(start) if start else date(1970, 1, 1)
    today = date.today()
    params = {
        "csv.x": "yes",
        "Datefrom": _boe_date(first),
        "Dateto": _boe_date(today),
        "SeriesCodes": code,
        "CSVF": "TN",
        "UsingCodes": "Y",
        "VPD": "Y",
        "VFD": "N",
    }
    raw = request(f"{_BASE}?{urlencode(params)}").decode("utf-8-sig")
    if raw.lstrip().startswith("<"):
        raise ValueError("Bank of England returned HTML instead of CSV")
    reader = csv.DictReader(StringIO(raw))
    if not reader.fieldnames or "DATE" not in reader.fieldnames or code not in reader.fieldnames:
        raise ValueError("Unexpected Bank of England CSV columns")
    observations = []
    for row in reader:
        raw_day = (row.get("DATE") or "").strip()
        if not raw_day:
            continue
        day = datetime.strptime(raw_day, "%d %b %Y").date().isoformat()
        if start and day < start:
            continue
        raw_val = (row.get(code) or "").strip()
        val = None if raw_val in ("", "..", "N/A") else float(raw_val)
        observations.append({"observation_date": day, "value": val, "status": None})
    if not observations and not start:
        raise ValueError("Bank of England returned no observations")
    _, unit, _ = SERIES[code]
    return {"frequency": "D", "unit": unit, "observations": observations}
