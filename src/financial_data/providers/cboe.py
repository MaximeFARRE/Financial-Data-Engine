"""Daily closing levels for selected Cboe volatility indices."""

import csv
from datetime import datetime
from io import StringIO


_COLUMNS = {"VIX": "CLOSE", "VIX3M": "CLOSE", "VIX9D": "CLOSE", "VVIX": "VVIX"}


def fetch(code, start, request):
    if code not in _COLUMNS:
        raise ValueError("Unsupported Cboe index")
    url = f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{code}_History.csv"
    reader = csv.DictReader(StringIO(request(url).decode("utf-8-sig")))
    if not reader.fieldnames or not {"DATE", _COLUMNS[code]}.issubset(reader.fieldnames):
        raise ValueError("Unexpected Cboe CSV response")
    prices = []
    for row in reader:
        day = datetime.strptime(row["DATE"].strip(), "%m/%d/%Y").date().isoformat()
        if start and day < start:
            continue
        prices.append(dict(session_date=day, open=None, high=None, low=None,
                           close=float(row[_COLUMNS[code]]), volume=None, adjusted_close=None, quality=None))
    return {"prices": prices}
