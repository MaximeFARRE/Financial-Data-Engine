"""Daily Stooq CSV prices; adjustment methodology is not assumed."""

import csv
from io import StringIO
import re
from urllib.parse import urlencode


def fetch(code, start, request):
    if not re.fullmatch(r"\^?[A-Za-z0-9][A-Za-z0-9._-]*", code):
        raise ValueError("Invalid Stooq symbol")
    params = {"s": code, "i": "d"}
    if start:
        params["d1"] = start.replace("-", "")
    data = request("https://stooq.com/q/d/l/?" + urlencode(params)).decode("utf-8-sig")
    reader = csv.DictReader(StringIO(data))
    if not reader.fieldnames or not {"Date", "Open", "High", "Low", "Close"}.issubset(reader.fieldnames):
        raise ValueError("Stooq returned no data or a non-CSV response")
    def number(value):
        return None if value is None or value.strip() in ("", "N/D", "NA") else float(value)
    prices = []
    for row in reader:
        prices.append(dict(session_date=row["Date"], open=number(row["Open"]), high=number(row["High"]),
                           low=number(row["Low"]), close=number(row["Close"]), volume=number(row.get("Volume")),
                           adjusted_close=None, quality=None))
    if not prices:
        raise ValueError("Stooq returned no observations")
    return {"prices": prices}
