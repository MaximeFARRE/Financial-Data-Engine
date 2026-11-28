"""Safe Rate daily US Treasury total-return index levels."""
import csv
from datetime import date
from io import StringIO

URL = "https://saferate.com/treasury/indices/returns/daily.csv"
INDICES = {
    "broad": "US Treasury 1+ year", "0103": "US Treasury 1-3 year",
    "0307": "US Treasury 3-7 year", "0710": "US Treasury 7-10 year",
    "1020": "US Treasury 10-20 year", "20PL": "US Treasury 20+ year",
    "BILL": "US Treasury 1-3 month bills", "SHRT": "US Treasury 1-12 month",
    "TIPS": "US Treasury inflation-linked", "AGG": "US Treasury aggregate",
    "FRN": "US Treasury floating rate",
}


def fetch(code, start, request):
    if code not in INDICES:
        raise ValueError("Unknown Safe Rate index")
    lines = request(URL).decode("utf-8-sig").splitlines()
    reader = csv.DictReader(line for line in lines if line and not line.startswith("#"))
    if not reader.fieldnames or not {"code", "date", "level"}.issubset(reader.fieldnames):
        raise ValueError("Safe Rate CSV columns missing")
    rows = []
    for row in reader:
        if row["code"] != code:
            continue
        day = date.fromisoformat(row["date"]).isoformat()
        if not start or day >= start:
            value = float(row["level"])
            if value <= 0:
                raise ValueError("Invalid Safe Rate index level")
            rows.append({"observation_date": day, "value": value, "status": None})
    if not rows and not start:
        raise ValueError("Safe Rate index is absent from CSV")
    return {"frequency": "D", "unit": "index points", "observations": rows}
