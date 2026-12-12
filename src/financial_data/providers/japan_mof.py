"""Japan Ministry of Finance official daily JGB constant-maturity interest rate CSVs (since 1974)."""

import csv
from datetime import datetime
from io import StringIO
import math

HIST_URL = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv"
CURRENT_URL = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv"

MATURITIES = ("1Y", "2Y", "3Y", "4Y", "5Y", "6Y", "7Y", "8Y", "9Y", "10Y", "15Y", "20Y", "25Y", "30Y", "40Y")


def _parse_csv(raw_bytes, maturity):
    text = raw_bytes.decode("cp932", errors="replace")
    lines = text.splitlines()
    header_idx = next((i for i, line in enumerate(lines[:5]) if line.startswith("Date,")), None)
    if header_idx is None:
        raise ValueError("Japan MoF JGB CSV header missing")
    reader = csv.DictReader(StringIO("\n".join(lines[header_idx:])))
    if not reader.fieldnames or maturity not in reader.fieldnames:
        raise ValueError(f"Japan MoF JGB maturity column missing: {maturity}")
    parsed = {}
    for row in reader:
        raw_day = (row.get("Date") or "").strip()
        if not raw_day or not raw_day[0].isdigit():
            continue
        try:
            day = datetime.strptime(raw_day, "%Y/%m/%d").date().isoformat()
        except ValueError:
            continue
        raw_val = (row.get(maturity) or "").strip()
        if raw_val in ("", "-", "NA"):
            val = None
        else:
            val = float(raw_val)
            if not math.isfinite(val):
                raise ValueError(f"Invalid Japan MoF JGB yield on {day}")
        parsed[day] = val
    return parsed


def fetch(code, start, request):
    if not isinstance(code, str) or code not in MATURITIES:
        raise ValueError("Unsupported Japan MoF JGB maturity")
    merged = {}
    # Current-month CSV is tiny and covers recent sessions; load full history when needed.
    current_data = _parse_csv(request(CURRENT_URL), code)
    if not start or not current_data or start < min(current_data):
        merged.update(_parse_csv(request(HIST_URL), code))
    merged.update(current_data)
    rows = [
        {"observation_date": day, "value": val, "status": None}
        for day, val in sorted(merged.items())
        if not start or day >= start
    ]
    if not rows and not start:
        raise ValueError("Japan MoF JGB returned no observations")
    return {"frequency": "D", "unit": "percent per annum", "observations": rows}
