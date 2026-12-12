"""Daily net-return levels and VSTOXX volatility from official STOXX endpoints."""

import csv
from datetime import datetime, time, timezone
from io import StringIO
from zoneinfo import ZoneInfo
import json
import re

INDICES = {
    'sx5t': ('EURO STOXX 50 Net Return', 'EU0009658152'),
    'sxxr': ('STOXX Europe 600 Net Return', 'EU0009658210'),
    'v2tx': ('EURO STOXX 50 Volatility (VSTOXX)', 'DE000A0G8342'),
}

VSTOXX_URL = 'https://www.stoxx.com/document/Indices/Current/HistoricalData/h_v2tx.txt'


def _fetch_vstoxx(start, request):
    raw = request(VSTOXX_URL).decode('utf-8-sig')
    reader = csv.DictReader(StringIO(raw), delimiter=';')
    if not reader.fieldnames or not {'Date', 'Symbol', 'Indexvalue'}.issubset(reader.fieldnames):
        raise ValueError('STOXX VSTOXX CSV header missing expected columns')
    now = datetime.now(ZoneInfo('Europe/Paris'))
    rows = []
    for item in reader:
        raw_date = (item.get('Date') or '').strip()
        if not raw_date:
            continue
        if (item.get('Symbol') or '').strip() != 'V2TX':
            raise ValueError('STOXX returned unexpected symbol in VSTOXX file')
        day = datetime.strptime(raw_date, '%d.%m.%Y').date().isoformat()
        if day == now.date().isoformat() and now.time() < time(18):
            continue
        raw_val = (item.get('Indexvalue') or '').strip()
        value = None if raw_val in ('', 'NA', '-') else float(raw_val)
        if not start or day >= start:
            rows.append({'observation_date': day, 'value': value, 'status': None})
    if not rows and not start:
        raise ValueError('STOXX returned no VSTOXX history')
    return {'frequency': 'D', 'unit': 'index points', 'observations': rows}


def fetch(code, start, request):
    if code not in INDICES:
        raise ValueError('Unsupported STOXX index')
    if code == 'v2tx':
        return _fetch_vstoxx(start, request)
    page = request('https://stoxx.com/index/' + code + '/').decode('utf-8')
    match_id = re.search(r"window\.chart_url_base\s*=\s*'[^']*isin=([A-Z0-9]+)'", page)
    match_data = re.search(r'window\.chart_data\s*=\s*(\[.*?\]);', page, re.S)
    if not match_id or match_id.group(1) != INDICES[code][1] or not match_data:
        raise ValueError('STOXX returned a different index or missing history')
    data = json.loads(match_data.group(1))
    now = datetime.now(ZoneInfo('Europe/Paris'))
    rows = []
    for item in data:
        if not isinstance(item, list) or len(item) != 2 or isinstance(item[0], bool) or not isinstance(item[0], (int, float)):
            raise ValueError('Invalid STOXX history row')
        day = datetime.fromtimestamp(item[0] / 1000, timezone.utc).date().isoformat()
        if day == now.date().isoformat() and now.time() < time(18):
            continue
        value = item[1]
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))):
            raise ValueError('Invalid STOXX index level')
        if not start or day >= start:
            rows.append({'observation_date': day, 'value': value, 'status': None})
    if not rows and not start:
        raise ValueError('STOXX returned no history')
    return {'frequency': 'D', 'unit': 'index points', 'observations': rows}
