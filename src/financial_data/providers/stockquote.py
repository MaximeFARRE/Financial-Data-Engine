"""Daily S&P 500 total-return index levels via the public StockQuote mirror."""

import csv
from datetime import date, datetime, time
from zoneinfo import ZoneInfo
from io import StringIO
from urllib.parse import urlencode


def fetch(code, start, request):
    if code != '^SP500TR':
        raise ValueError('Unsupported StockQuote total return index')
    params = {'ticker': code, 'start_date': '1988-01-01', 'end_date': date.today().isoformat(),
              'interval': '1d', 'range': 'max'}
    content = request('https://www.stockquote.io/download_csv?' + urlencode(params)).decode('utf-8-sig')
    reader = csv.DictReader(StringIO(content))
    if not reader.fieldnames or not {'Date', 'Close'}.issubset(reader.fieldnames):
        raise ValueError('StockQuote history columns are missing')
    rows = []
    now = datetime.now(ZoneInfo('America/New_York'))
    for item in reader:
        day = date.fromisoformat(item['Date']).isoformat()
        value = item['Close']
        if value is None:
            raise ValueError('Invalid StockQuote row')
        if day == now.date().isoformat() and now.time() < time(16):
            continue
        if not start or day >= start:
            rows.append({'observation_date': day, 'value': None if value.strip() == '' else float(value), 'status': None})
    if not rows and not start:
        raise ValueError('StockQuote returned no history')
    rows.sort(key=lambda row: row['observation_date'])
    for left, right in zip(rows, rows[1:]):
        if (date.fromisoformat(right['observation_date']) - date.fromisoformat(left['observation_date'])).days > 14:
            raise ValueError('StockQuote history has an unexplained gap exceeding 14 days')
    return {'frequency': 'D', 'unit': 'index points', 'observations': rows}
