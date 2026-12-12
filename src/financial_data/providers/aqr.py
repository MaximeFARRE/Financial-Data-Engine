"""AQR Data Library monthly academic factor returns (QMJ, BAB) from public XLSX workbooks."""

from datetime import date, datetime
from io import BytesIO
import math

import openpyxl

DATASETS = {
    "qmj": (
        "https://www.aqr.com/-/media/AQR/Documents/Insights/Data-Sets/Quality-Minus-Junk-Factors-Monthly.xlsx",
        "QMJ Factors",
        "Quality Minus Junk (QMJ)",
    ),
    "bab": (
        "https://www.aqr.com/-/media/AQR/Documents/Insights/Data-Sets/Betting-Against-Beta-Equity-Factors-Monthly.xlsx",
        "BAB Factors",
        "Betting Against Beta (BAB)",
    ),
}

REGIONS = ("USA", "Global", "Global Ex USA", "Europe", "North America", "Pacific")


def parse_code(code):
    if not isinstance(code, str) or "/" not in code:
        raise ValueError("AQR code must be DATASET/REGION (e.g. qmj/USA)")
    dataset, _, region = code.partition("/")
    if dataset not in DATASETS or region not in REGIONS:
        raise ValueError("Unsupported AQR dataset or region")
    return dataset, region


def _parse_date(value):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(text, fmt).date().isoformat()
            except ValueError:
                pass
    return None


def fetch(code, start, request):
    dataset, region = parse_code(code)
    url, sheet_name, _ = DATASETS[dataset]
    raw = request(url)
    wb = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True)
    try:
        if sheet_name not in wb.sheetnames:
            raise ValueError(f"AQR worksheet missing: {sheet_name}")
        ws = wb[sheet_name]
        header_idx = None
        col_idx = None
        rows = []
        for idx, row in enumerate(ws.iter_rows(values_only=True)):
            if header_idx is None:
                labels = [str(cell).strip() if cell is not None else "" for cell in row]
                if "DATE" in labels and region in labels:
                    header_idx = idx
                    col_idx = labels.index(region)
                continue
            if not row or row[0] in (None, ""):
                continue
            day = _parse_date(row[0])
            if day is None:
                continue
            if start and day < start:
                continue
            raw_val = row[col_idx] if col_idx < len(row) else None
            if raw_val in (None, "", "."):
                val = None
            else:
                if isinstance(raw_val, bool):
                    raise ValueError(f"Invalid AQR factor return on {day}")
                val = float(raw_val)
                if not math.isfinite(val):
                    raise ValueError(f"Invalid AQR factor return on {day}")
            rows.append({"observation_date": day, "value": val, "status": None})
    finally:
        wb.close()
    if header_idx is None or (not rows and not start):
        raise ValueError("AQR factor table or observations missing")
    return {"frequency": "M", "unit": "ratio (decimal)", "observations": rows}
