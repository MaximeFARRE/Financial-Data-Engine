"""Federal Reserve Bank of Cleveland monthly model inflation expectations and real rates."""

from datetime import date, datetime
from io import BytesIO
import math

from openpyxl import load_workbook

URL = "https://www.clevelandfed.org/-/media/files/webcharts/inflationexpectations/inflation-expectations.xlsx?sc_lang=en"

SERIES = {
    "exp_inf_1y": ("Expected Inflation", "1 year Expected Inflation", "ratio (decimal)", "1-year model expected inflation"),
    "exp_inf_2y": ("Expected Inflation", "2 year Expected Inflation", "ratio (decimal)", "2-year model expected inflation"),
    "exp_inf_5y": ("Expected Inflation", "5 year Expected Inflation", "ratio (decimal)", "5-year model expected inflation"),
    "exp_inf_10y": ("Expected Inflation", "10 year Expected Inflation", "ratio (decimal)", "10-year model expected inflation"),
    "exp_inf_20y": ("Expected Inflation", "20 year Expected Inflation", "ratio (decimal)", "20-year model expected inflation"),
    "exp_inf_30y": ("Expected Inflation", "30 year Expected Inflation", "ratio (decimal)", "30-year model expected inflation"),
    "ten_year_exp_inf_pct": ("Ten-year Expected Chart", "10 year Expected Inflation", "percent", "10-year expected inflation (percent)"),
    "real_risk_premium_10y": ("Ten-year Expected Chart", "Real Risk Premium", "percent", "10-year real risk premium"),
    "inflation_risk_premium_10y": ("Ten-year Expected Chart", "Inflation Risk Premium", "percent", "10-year inflation risk premium"),
    "real_rate_1m": ("Real Interest Rate", "Real Rate 1-month", "ratio (decimal)", "1-month model real interest rate"),
    "real_rate_1y": ("Real Interest Rate", "Real Rate 1-year", "ratio (decimal)", "1-year model real interest rate"),
    "real_rate_10y": ("Real Interest Rate", "Real Rate 10-year", "ratio (decimal)", "10-year model real interest rate"),
}


def _parse_date(raw):
    if isinstance(raw, datetime):
        return raw.date().isoformat()
    if isinstance(raw, date):
        return raw.isoformat()
    if isinstance(raw, str) and raw.strip():
        return date.fromisoformat(raw.strip()[:10]).isoformat()
    return None


def fetch(code, start, request):
    if not isinstance(code, str) or code not in SERIES:
        raise ValueError("Unsupported Cleveland Fed series code")
    sheet_name, column_name, unit, _ = SERIES[code]
    content = request(URL)
    try:
        workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    except Exception:
        raise ValueError("Invalid Cleveland Fed workbook") from None
    try:
        if sheet_name not in workbook.sheetnames:
            raise ValueError("Cleveland Fed sheet missing")
        it = workbook[sheet_name].iter_rows(values_only=True)
        header_row = next(it, None)
        if not header_row:
            raise ValueError("Cleveland Fed header missing")
        header = [cell.strip() if isinstance(cell, str) else cell for cell in header_row]
        if header.count(column_name) != 1:
            raise ValueError("Cleveland Fed expected column missing or ambiguous")
        idx = header.index(column_name)
        observations = []
        for row in it:
            if not row or row[0] is None:
                continue
            day = _parse_date(row[0])
            if not day:
                continue
            if start and day < start:
                continue
            raw = row[idx] if idx < len(row) else None
            if raw is None or (isinstance(raw, str) and not raw.strip()):
                value = None
            elif isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(raw):
                raise ValueError("Invalid Cleveland Fed numeric observation")
            else:
                value = float(raw)
            observations.append({"observation_date": day, "value": value, "status": None})
        if not observations and not start:
            raise ValueError("Cleveland Fed series is empty")
        return {"frequency": "M", "unit": unit, "observations": observations}
    finally:
        workbook.close()
