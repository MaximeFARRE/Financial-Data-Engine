"""World Bank Pink Sheet monthly commodity price series."""

from datetime import date
from io import BytesIO
import math
import re

from openpyxl import load_workbook

PAGE = 'https://www.worldbank.org/en/research/commodity-markets'


def fetch(code, start, request):
    if not isinstance(code, str) or not code.strip():
        raise ValueError('Commodity name is required')
    html = request(PAGE).decode('utf-8')
    matches = set(re.findall(r'https://thedocs\.worldbank\.org/en/doc/[A-Za-z0-9-]+/related/CMO-Historical-Data-Monthly\.xlsx', html))
    if len(matches) != 1:
        raise ValueError('World Bank monthly workbook link is missing or ambiguous')
    content = request(matches.pop())
    try:
        workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    except Exception:
        raise ValueError('Invalid World Bank commodity workbook') from None
    try:
        if 'Monthly Prices' not in workbook.sheetnames:
            raise ValueError('World Bank monthly price sheet missing')
        if 'Mismatch Details' in workbook.sheetnames:
            issues = workbook['Mismatch Details'].iter_rows(min_row=5, values_only=True)
            if any(len(row) > 1 and row[1] == code for row in issues):
                raise ValueError('World Bank workbook flags a discrepancy for this commodity')
        it = workbook['Monthly Prices'].iter_rows(values_only=True)
        rows = [next(it) for _ in range(6)]
        names = [v.strip() if isinstance(v, str) else v for v in rows[4]]
        if names.count(code) != 1:
            raise ValueError('Commodity is absent or ambiguous in World Bank workbook')
        idx = names.index(code)
        unit = rows[5][idx]
        if not isinstance(unit, str) or not unit.strip():
            raise ValueError('World Bank commodity unit missing')
        output = []
        for row in it:
            period = row[0]
            if not isinstance(period, str) or not re.fullmatch(r'\d{4}M\d{2}', period):
                continue
            day = date(int(period[:4]), int(period[-2:]), 1).isoformat()
            if start and day < start:
                continue
            raw = row[idx]
            if raw is None or (isinstance(raw, str) and raw.strip() in ('', '..', '...', '…')):
                value = None
            elif isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(raw):
                raise ValueError('Invalid World Bank commodity observation')
            else:
                value = float(raw)
            output.append({'observation_date': day, 'value': value, 'status': None})
        if not output and not start:
            raise ValueError('World Bank commodity series is empty')
        return {'frequency': 'M', 'unit': unit.strip(), 'observations': output}
    finally:
        workbook.close()
