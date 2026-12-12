"""New York Fed reference rates and Global Supply Chain Pressure Index (GSCPI)."""

from datetime import date, datetime
from io import BytesIO
import json
import math
from urllib.parse import urlencode

GSCPI_URL = "https://www.newyorkfed.org/medialibrary/research/interactives/gscpi/downloads/gscpi_data.xlsx"
ACM_URL = "https://www.newyorkfed.org/medialibrary/media/research/data_indicators/ACMTermPremium.xls"
ACM_SERIES = {
    "ACMTP01": "NY Fed ACM 1-Year Treasury Term Premium",
    "ACMTP02": "NY Fed ACM 2-Year Treasury Term Premium",
    "ACMTP05": "NY Fed ACM 5-Year Treasury Term Premium",
    "ACMTP10": "NY Fed ACM 10-Year Treasury Term Premium",
    "ACMY02": "NY Fed ACM 2-Year Fitted Treasury Yield",
    "ACMY05": "NY Fed ACM 5-Year Fitted Treasury Yield",
    "ACMY10": "NY Fed ACM 10-Year Fitted Treasury Yield",
}

_GROUP = {"SOFR": "secured", "TGCR": "secured", "BGCR": "secured", "EFFR": "unsecured", "OBFR": "unsecured", "SOFRAI": "secured"}
_DETAIL_FIELDS = {"percentPercentile1", "percentPercentile25", "percentPercentile75", "percentPercentile99", "volumeInBillions"}
_EFFR_FIELDS = {"targetRateFrom", "targetRateTo", "intraDayLow", "intraDayHigh", "stdDeviation"}
_AVERAGE_FIELDS = {"average30day", "average90day", "average180day", "index"}


def definition(code):
    base, separator, field = code.partition(".")
    allowed = _AVERAGE_FIELDS if base == "SOFRAI" else _DETAIL_FIELDS | (_EFFR_FIELDS if base == "EFFR" else set())
    if base not in _GROUP or (separator and field not in allowed) or (base == "SOFRAI" and not separator):
        raise ValueError("Unsupported New York Fed reference rate field")
    field = field if separator else "percentRate"
    if field == "volumeInBillions":
        return base, field, "USD billions", "transaction volume"
    if field == "index":
        return base, field, "index", "compounded SOFR index"
    return base, field, "percent per annum", "reference rate"


def fetch(code, start, request):
    base, field, unit, _ = definition(code)
    params = urlencode({"startDate": start or "1900-01-01", "endDate": date.today().isoformat()})
    url = f"https://markets.newyorkfed.org/api/rates/{_GROUP[base]}/{base.lower()}/search.json?{params}"
    data = json.loads(request(url))
    if not isinstance(data, dict) or not isinstance(data.get("refRates"), list):
        raise ValueError("New York Fed returned an invalid response")
    rows = []
    for item in data["refRates"]:
        if item.get("type") != base:
            raise ValueError("New York Fed returned a different rate")
        day = date.fromisoformat(item["effectiveDate"]).isoformat()
        if field not in item:
            continue
        value = item[field]
        if value == "NA":
            value = None
        if isinstance(value, bool) or (value is not None and not isinstance(value, (int, float))):
            raise ValueError("Invalid New York Fed rate")
        flag = item.get("revisionIndicator") or None
        footnote = item.get("footnoteId")
        status = json.dumps({"revision": flag, "footnote": footnote}, sort_keys=True) if flag or footnote is not None else None
        rows.append({"observation_date": day, "value": value, "status": status})
    return {"frequency": "D", "unit": unit, "observations": rows}


def _parse_gscpi_date(value, datemode=None):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (int, float)) and not isinstance(value, bool) and datemode is not None:
        import xlrd
        y, m, d = xlrd.xldate_as_tuple(value, datemode)[:3]
        return f"{y:04d}-{m:02d}-{d:02d}"
    if isinstance(value, str):
        text = value.strip()
        for fmt in ("%d-%b-%Y", "%Y-%m-%d", "%m/%d/%Y"):
            try:
                return datetime.strptime(text, fmt).date().isoformat()
            except ValueError:
                pass
    return None


def fetch_gscpi(code, start, request):
    """Read the NY Fed Global Supply Chain Pressure Index workbook (.xls or .xlsx)."""
    if code != "GSCPI":
        raise ValueError("Unsupported NY Fed GSCPI code; expected 'GSCPI'")
    raw = request(GSCPI_URL)
    sheet_name = "GSCPI Monthly Data"
    rows = []
    if raw[:4] == b"PK\x03\x04":
        import openpyxl
        wb = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True)
        try:
            if sheet_name not in wb.sheetnames:
                raise ValueError(f"NY Fed GSCPI worksheet missing: {sheet_name}")
            ws = wb[sheet_name]
            iter_rows = list(ws.iter_rows(values_only=True))
        finally:
            wb.close()
        datemode = None
    else:
        import xlrd
        wb = xlrd.open_workbook(file_contents=raw)
        if sheet_name not in wb.sheet_names():
            raise ValueError(f"NY Fed GSCPI worksheet missing: {sheet_name}")
        ws = wb.sheet_by_name(sheet_name)
        iter_rows = [[ws.cell_value(r, c) for c in range(min(2, ws.ncols))] for r in range(ws.nrows)]
        datemode = wb.datemode

    header_found = False
    for row in iter_rows:
        if not row or len(row) < 2:
            continue
        if not header_found:
            if str(row[0]).strip() == "Date" and str(row[1]).strip() == "GSCPI":
                header_found = True
            continue
        day = _parse_gscpi_date(row[0], datemode)
        if day is None:
            continue
        if start and day < start:
            continue
        raw_val = row[1]
        if raw_val in ("", None, "NA"):
            val = None
        else:
            if isinstance(raw_val, bool):
                raise ValueError(f"Invalid NY Fed GSCPI value on {day}")
            val = float(raw_val)
            if not math.isfinite(val):
                raise ValueError(f"Invalid NY Fed GSCPI value on {day}")
        rows.append({"observation_date": day, "value": val, "status": None})
    if not header_found or (not rows and not start):
        raise ValueError("NY Fed GSCPI data missing or unexpected format")
    return {"frequency": "M", "unit": "standard deviations from average", "observations": rows}


def fetch_acm(code, start, request):
    """Read daily Adrian-Crump-Moench (ACM) Treasury term premia or fitted yields."""
    if not isinstance(code, str) or code not in ACM_SERIES:
        raise ValueError("Unsupported NY Fed ACM series code")
    raw = request(ACM_URL)
    sheet_name = "ACM Daily"
    if raw[:4] == b"PK\x03\x04":
        import openpyxl
        wb = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True)
        try:
            if sheet_name not in wb.sheetnames:
                raise ValueError(f"NY Fed ACM worksheet missing: {sheet_name}")
            iter_rows = list(wb[sheet_name].iter_rows(values_only=True))
        finally:
            wb.close()
        datemode = None
    else:
        import xlrd
        wb = xlrd.open_workbook(file_contents=raw)
        if sheet_name not in wb.sheet_names():
            raise ValueError(f"NY Fed ACM worksheet missing: {sheet_name}")
        ws = wb.sheet_by_name(sheet_name)
        iter_rows = [[ws.cell_value(r, c) for c in range(ws.ncols)] for r in range(ws.nrows)]
        datemode = wb.datemode
    if not iter_rows:
        raise ValueError("NY Fed ACM workbook is empty")
    headers = [str(cell).strip() if cell is not None else "" for cell in iter_rows[0]]
    if "DATE" not in headers or code not in headers:
        raise ValueError(f"NY Fed ACM column missing: {code}")
    date_idx, val_idx = headers.index("DATE"), headers.index(code)
    rows = []
    for row in iter_rows[1:]:
        if not row or date_idx >= len(row):
            continue
        day = _parse_gscpi_date(row[date_idx], datemode)
        if day is None:
            continue
        if start and day < start:
            continue
        raw_val = row[val_idx] if val_idx < len(row) else None
        if raw_val in ("", None, "NA"):
            val = None
        else:
            if isinstance(raw_val, bool):
                raise ValueError(f"Invalid NY Fed ACM value on {day}")
            val = float(raw_val)
            if not math.isfinite(val):
                raise ValueError(f"Invalid NY Fed ACM value on {day}")
        rows.append({"observation_date": day, "value": val, "status": None})
    if not rows and not start:
        raise ValueError("NY Fed ACM returned no observations")
    return {"frequency": "D", "unit": "percent per annum", "observations": rows}
