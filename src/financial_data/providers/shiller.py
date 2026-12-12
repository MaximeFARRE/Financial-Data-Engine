"""Robert Shiller long-term US stock market and CAPE dataset (monthly since 1871)."""

import math
import re

import xlrd

PAGE = "https://shillerdata.com/"

# code -> (column_header_match, label, unit, value_kind)
SERIES = {
    "cape": ("Earnings Ratio P/E10 or CAPE", "Shiller S&P 500 CAPE (P/E10)", "ratio", "cyclically adjusted P/E"),
    "tr_cape": ("Earnings Ratio TR P/E10 or TR CAPE", "Shiller S&P 500 Total Return CAPE (TR P/E10)", "ratio", "total-return cyclically adjusted P/E"),
    "excess_cape_yield": ("Excess CAPE Yield", "Shiller Excess CAPE Yield (ECY)", "ratio (decimal)", "excess earnings yield over 10Y real rate"),
    "sp500_price": ("S&P Comp. P", "Shiller S&P Composite Monthly Average Price", "index points", "monthly average price level"),
    "sp500_real_tr_price": ("Real Total Return Price", "Shiller S&P 500 Real Total Return Price", "index points (real)", "inflation-adjusted total return index"),
    "sp500_dividend": ("Dividend D", "Shiller S&P 500 Trailing 12M Dividend", "index points", "trailing 12m dividend"),
    "sp500_earnings": ("Earnings E", "Shiller S&P 500 Trailing 12M Earnings", "index points", "trailing 12m earnings"),
    "gs10": ("Long Interest Rate GS10", "Shiller US 10-Year Treasury Rate (GS10)", "percent per annum", "long-term interest rate"),
    "real_total_bond_return": ("Real Total Bond Returns", "Shiller US 10-Year Real Total Bond Return Index", "index points (real)", "inflation-adjusted bond total return index"),
}


def _discover_xls_url(html):
    match = re.search(r'(?:https?:)?//[^\s"\'<>\\]*ie_data\.xls[^\s"\'<>\\]*', html, re.I)
    if not match:
        raise ValueError("Shiller ie_data.xls download link not found on shillerdata.com")
    url = match.group(0)
    return "https:" + url if url.startswith("//") else url


def _parse_shiller_month(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and math.isfinite(value):
        text = f"{value:.2f}"
    elif isinstance(value, str):
        text = value.strip()
    else:
        return None
    match = re.fullmatch(r"(\d{4})\.(\d{2})", text)
    if not match:
        return None
    year, month = int(match.group(1)), int(match.group(2))
    if not (1800 <= year <= 2200 and 1 <= month <= 12):
        return None
    return f"{year:04d}-{month:02d}-01"


def fetch(code, start, request):
    if not isinstance(code, str) or code not in SERIES:
        raise ValueError("Unsupported Shiller series code")
    header_token, _, unit, _ = SERIES[code]
    html = request(PAGE).decode("utf-8", errors="replace")
    xls_url = _discover_xls_url(html)
    raw = request(xls_url)
    wb = xlrd.open_workbook(file_contents=raw)
    if "Data" not in wb.sheet_names():
        raise ValueError("Shiller 'Data' worksheet missing")
    ws = wb.sheet_by_name("Data")
    col_idx = None
    for c in range(ws.ncols):
        combined = " ".join(
            str(ws.cell_value(r_i, c)).strip()
            for r_i in range(min(8, ws.nrows))
            if str(ws.cell_value(r_i, c)).strip()
        )
        if header_token in combined:
            # Disambiguate 'CAPE' from 'TR CAPE' / 'Excess CAPE Yield'
            if code == "cape" and ("TR P/E10" in combined or "Excess" in combined):
                continue
            col_idx = c
            break
    if col_idx is None:
        raise ValueError(f"Shiller column not found: {header_token}")

    rows = []
    for r_i in range(ws.nrows):
        day = _parse_shiller_month(ws.cell_value(r_i, 0))
        if day is None:
            continue
        if start and day < start:
            continue
        raw_val = ws.cell_value(r_i, col_idx)
        if raw_val in ("", None, "NA", "N/A"):
            val = None
        else:
            if isinstance(raw_val, bool):
                raise ValueError(f"Invalid Shiller value on {day}")
            val = float(raw_val)
            if not math.isfinite(val):
                raise ValueError(f"Invalid Shiller value on {day}")
        rows.append({"observation_date": day, "value": val, "status": None})
    if not rows and not start:
        raise ValueError("Shiller workbook returned no observations")
    return {"frequency": "M", "unit": unit, "observations": rows}
