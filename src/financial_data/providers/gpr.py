"""Caldara & Iacoviello Geopolitical Risk Index (GPR) — monthly (since 1900) and daily (since 1985)."""

from datetime import date, timedelta
import math
import re

import xlrd

MONTHLY_URL = "https://www.matteoiacoviello.com/gpr_files/data_gpr_export.xls"
DAILY_URL = "https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.xls"

# code -> (url, frequency, column, label)
SERIES = {
    "gpr": (MONTHLY_URL, "M", "GPR", "Geopolitical Risk Index (Recent, Monthly)"),
    "gprt": (MONTHLY_URL, "M", "GPRT", "Geopolitical Threats Index (Recent, Monthly)"),
    "gpra": (MONTHLY_URL, "M", "GPRA", "Geopolitical Acts Index (Recent, Monthly)"),
    "gprh": (MONTHLY_URL, "M", "GPRH", "Geopolitical Risk Index (Historical since 1900, Monthly)"),
    "gprht": (MONTHLY_URL, "M", "GPRHT", "Geopolitical Threats Index (Historical since 1900, Monthly)"),
    "gprha": (MONTHLY_URL, "M", "GPRHA", "Geopolitical Acts Index (Historical since 1900, Monthly)"),
    "gprd": (DAILY_URL, "D", "GPRD", "Geopolitical Risk Index (Daily since 1985)"),
    "gprd_act": (DAILY_URL, "D", "GPRD_ACT", "Geopolitical Acts Index (Daily)"),
    "gprd_threat": (DAILY_URL, "D", "GPRD_THREAT", "Geopolitical Threats Index (Daily)"),
    "gprd_ma30": (DAILY_URL, "D", "GPRD_MA30", "Geopolitical Risk Index 30-Day Moving Average (Daily)"),
}


def _parse_date(ws, row_idx, col_idx, datemode, frequency):
    ctype = ws.cell_type(row_idx, col_idx)
    val = ws.cell_value(row_idx, col_idx)
    if frequency == "D":
        text = str(int(val)) if isinstance(val, float) and val.is_integer() else str(val).strip()
        if re.fullmatch(r"\d{8}", text):
            return f"{text[:4]}-{text[4:6]}-{text[6:8]}"
        if ctype == xlrd.XL_CELL_DATE:
            y, m, d = xlrd.xldate_as_tuple(val, datemode)[:3]
            return f"{y:04d}-{m:02d}-{d:02d}"
        return None
    if ctype == xlrd.XL_CELL_DATE:
        if datemode == 0 and isinstance(val, (int, float)) and 1 <= val < 60:
            # Excel's 1900 date system treats serial 1 as 1900-01-01; xlrd raises XLDateAmbiguous below serial 61.
            day = date(1899, 12, 31) + timedelta(days=int(val))
            return f"{day.year:04d}-{day.month:02d}-01"
        y, m, _ = xlrd.xldate_as_tuple(val, datemode)[:3]
        return f"{y:04d}-{m:02d}-01"
    if isinstance(val, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", val.strip()):
        return val.strip()[:7] + "-01"
    return None


def fetch(code, start, request):
    if not isinstance(code, str) or code not in SERIES:
        raise ValueError("Unsupported GPR series code")
    url, frequency, column, _ = SERIES[code]
    raw = request(url)
    wb = xlrd.open_workbook(file_contents=raw)
    ws = wb.sheet_by_index(0)
    if ws.nrows < 2:
        raise ValueError("GPR workbook is empty")
    headers = [str(ws.cell_value(0, c)).strip() for c in range(ws.ncols)]
    date_col_name = "DAY" if frequency == "D" else "month"
    if date_col_name not in headers or column not in headers:
        raise ValueError(f"GPR expected columns missing: {date_col_name}, {column}")
    date_col = headers.index(date_col_name)
    val_col = headers.index(column)

    rows = []
    for r_i in range(1, ws.nrows):
        day = _parse_date(ws, r_i, date_col, wb.datemode, frequency)
        if day is None:
            continue
        if start and day < start:
            continue
        raw_val = ws.cell_value(r_i, val_col)
        if raw_val in ("", None, "NA", "."):
            val = None
        else:
            if isinstance(raw_val, bool):
                raise ValueError(f"Invalid GPR value on {day}")
            val = float(raw_val)
            if not math.isfinite(val):
                raise ValueError(f"Invalid GPR value on {day}")
        rows.append({"observation_date": day, "value": val, "status": None})
    if not rows and not start:
        raise ValueError("GPR workbook returned no observations")
    return {"frequency": frequency, "unit": "index (1985-2019=100)", "observations": rows}
