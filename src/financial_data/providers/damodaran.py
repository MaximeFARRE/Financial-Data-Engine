"""Aswath Damodaran (NYU Stern) annual US equity valuation and implied ERP series."""

from datetime import date
from io import BytesIO
import math

from openpyxl import load_workbook

URL = "https://pages.stern.nyu.edu/~adamodar/pc/datasets/histimpl.xlsx"
SHEET = "Historical Impl Premiums"

SERIES = {
    "implied_erp_fcfe": ("Implied ERP (FCFE)", "ratio (decimal)", "implied equity risk premium (FCFE)"),
    "implied_erp_ddm": ("Implied Premium (DDM)", "ratio (decimal)", "implied equity risk premium (DDM)"),
    "earnings_yield": ("Earnings Yield", "ratio (decimal)", "S&P 500 earnings yield"),
    "dividend_yield": ("Dividend Yield", "ratio (decimal)", "S&P 500 dividend yield"),
    "sp500_earnings": ("Earnings*", "USD per index unit", "S&P 500 annual earnings"),
    "sp500_dividends": ("Dividends*", "USD per index unit", "S&P 500 annual dividends"),
    "sp500_dividends_buybacks": ("Dividends + Buybacks", "USD per index unit", "S&P 500 dividends and buybacks"),
    "earnings_growth": ("Change in Earnings", "ratio (decimal)", "S&P 500 annual earnings growth"),
    "analyst_growth_est": ("Analyst Growth Estimate", "ratio (decimal)", "consensus earnings growth estimate"),
    "erp_to_riskfree": ("ERP/Riskfree Rate", "ratio", "implied ERP to Treasury bond yield ratio"),
}


def fetch(code, start, request):
    if not isinstance(code, str) or code not in SERIES:
        raise ValueError("Unsupported Damodaran series code")
    column_name, unit, _ = SERIES[code]
    content = request(URL)
    try:
        workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    except Exception:
        raise ValueError("Invalid Damodaran workbook") from None
    try:
        if SHEET not in workbook.sheetnames:
            raise ValueError("Damodaran historical sheet missing")
        it = workbook[SHEET].iter_rows(values_only=True)
        header = None
        for row in it:
            if row and isinstance(row[0], str) and row[0].strip() == "Year":
                header = [cell.strip() if isinstance(cell, str) else cell for cell in row]
                break
        if header is None or header.count(column_name) != 1:
            raise ValueError("Damodaran expected column missing or ambiguous")
        idx = header.index(column_name)
        observations = []
        for row in it:
            if not row or row[0] is None:
                continue
            raw_year = row[0]
            if isinstance(raw_year, bool) or not isinstance(raw_year, (int, float)):
                continue
            year = int(raw_year)
            if year != raw_year or not 1900 <= year <= 2100:
                continue
            day = date(year, 1, 1).isoformat()
            if start and day < start:
                continue
            raw = row[idx] if idx < len(row) else None
            if raw is None or (isinstance(raw, str) and not raw.strip()):
                value = None
            elif isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(raw):
                raise ValueError("Invalid Damodaran numeric observation")
            else:
                value = float(raw)
            observations.append({"observation_date": day, "value": value, "status": None})
        if not observations and not start:
            raise ValueError("Damodaran series is empty")
        return {"frequency": "A", "unit": unit, "observations": observations}
    finally:
        workbook.close()
