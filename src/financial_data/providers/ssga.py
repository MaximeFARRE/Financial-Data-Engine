"""Official State Street US ETF daily NAV, without dividend or split adjustments."""

from datetime import datetime
from io import BytesIO
import math
import re

from openpyxl import load_workbook


def fetch(ticker, start, request):
    if not isinstance(ticker, str) or not re.fullmatch(r'[A-Z][A-Z0-9]{0,9}', ticker):
        raise ValueError('Invalid State Street ETF ticker')
    url = 'https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-' + ticker.lower() + '.xlsx'
    content = request(url)
    try:
        workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    except Exception:
        raise ValueError('State Street returned invalid NAV workbook') from None
    try:
        if 'navhist' not in workbook.sheetnames:
            raise ValueError('State Street NAV worksheet missing')
        rows = workbook['navhist'].iter_rows(values_only=True)
        fund = next(rows, ())
        symbol = next(rows, ())
        if len(fund) < 2 or fund[0] != 'Fund Name:' or not isinstance(fund[1], str) or not fund[1].strip():
            raise ValueError('State Street fund name missing')
        if len(symbol) < 2 or symbol[0] != 'Ticker Symbol:' or symbol[1] != ticker:
            raise ValueError('State Street returned a different ticker')
        header_found, seen, valid_seen, prices = False, False, False, []
        missing = 0
        for row in rows:
            if not header_found:
                if len(row) >= 2 and row[0] == 'Date' and row[1] == 'NAV':
                    header_found = True
                continue
            if not row or row[0] is None:
                if seen:
                    break
                continue
            value = row[1]
            if isinstance(row[0], datetime):
                day = row[0].date().isoformat()
            elif isinstance(row[0], str):
                try:
                    day = datetime.strptime(row[0], '%d-%b-%Y').date().isoformat()
                except ValueError:
                    raise ValueError('Invalid State Street NAV date') from None
            else:
                raise ValueError('Invalid State Street NAV date')
            seen = True
            if value is None or (not isinstance(value, bool) and value == 0):
                if not start or day >= start:
                    missing += 1
                continue
            if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value) or value < 0:
                raise ValueError('Invalid State Street NAV')
            valid_seen = True
            if not start or day >= start:
                prices.append(dict(session_date=day, open=None, high=None, low=None, close=float(value),
                                   volume=None, adjusted_close=None, quality=None))
        if not header_found or not seen or not valid_seen:
            raise ValueError('State Street NAV workbook has no matching observations')
        return {'definition': {'fund_name': fund[1], 'ticker': ticker}, 'prices': prices,
                'quality': {'missing_nav_rows': missing}}
    finally:
        workbook.close()
