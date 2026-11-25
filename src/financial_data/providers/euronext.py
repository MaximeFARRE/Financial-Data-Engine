"""Euronext's public rolling daily history for identified total-return indices."""

import csv
from datetime import datetime, time
from zoneinfo import ZoneInfo
from io import StringIO
from urllib.parse import urlencode

INDICES = {
    'QS0011131834-XPAR': ('CAC 40 Gross Total Return', 'gross total return'),
    'QS0011131826-XPAR': ('CAC 40 Net Total Return', 'net total return'),
}


def fetch(code, start, request):
    if code not in INDICES:
        raise ValueError('Unsupported Euronext total return index')
    params = urlencode({'format': 'csv', 'decimal_separator': '.', 'date_form': 'd/m/Y'})
    raw = request('https://live.euronext.com/en/ajax/AwlHistoricalPrice/getFullDownloadAjax/' + code + '?' + params).decode('utf-8-sig')
    lines = raw.splitlines()
    if len(lines) < 5 or lines[2].strip('"') != code.split('-')[0]:
        raise ValueError('Euronext returned an unexpected instrument')
    reader = csv.DictReader(StringIO('\n'.join(lines[3:])), delimiter=';')
    if not reader.fieldnames or not {'Date', 'Close'}.issubset(reader.fieldnames):
        raise ValueError('Euronext history columns are missing')
    rows = []
    now = datetime.now(ZoneInfo('Europe/Paris'))
    for item in reader:
        day = datetime.strptime(item['Date'], '%d/%m/%Y').date().isoformat()
        if day == now.date().isoformat() and now.time() < time(17, 30):
            continue
        raw_value = item['Close'].strip()
        value = None if raw_value in ('', 'N/A', '-') else float(raw_value)
        rows.append({'observation_date': day, 'value': value, 'status': None})
    if not rows:
        raise ValueError('Euronext returned no observations')
    rows.sort(key=lambda x: x['observation_date'])
    if start and start < rows[0]['observation_date']:
        raise ValueError('Euronext rolling history no longer reaches the last stored date; history has a gap')
    if start:
        rows = [row for row in rows if row['observation_date'] >= start]
    return {'frequency': 'D', 'unit': 'index points', 'observations': rows}
