"""GoldPrice.com daily gold reference price, a third-party composite."""
import csv
from datetime import date
from io import StringIO
import math

URL = "https://goldprice.com/gold-price-history.csv"


def fetch(code, start, request):
    if code != "GOLD_USD_OZ":
        raise ValueError("Unknown GoldPrice.com series")
    lines = request(URL).decode("utf-8-sig").splitlines()
    reader = csv.DictReader(line for line in lines if line and not line.startswith("#"))
    if reader.fieldnames != ["date", "close_usd_per_troy_oz"]:
        raise ValueError("GoldPrice.com CSV columns changed")
    rows = []
    for item in reader:
        day = date.fromisoformat(item["date"]).isoformat()
        value = float(item["close_usd_per_troy_oz"])
        if not math.isfinite(value) or value <= 0:
            raise ValueError("Invalid gold price")
        if not start or day >= start:
            rows.append({"observation_date": day, "value": value, "status": None})
    if not rows and not start:
        raise ValueError("GoldPrice.com series is empty")
    return {"frequency": "D", "unit": "USD per troy ounce", "observations": rows}
