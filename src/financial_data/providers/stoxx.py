"""Daily net-return levels embedded in official STOXX index pages."""

from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo
import json
import re

INDICES = {
    'sx5t': ('EURO STOXX 50 Net Return', 'EU0009658152'),
    'sxxr': ('STOXX Europe 600 Net Return', 'EU0009658210'),
}


def fetch(code, start, request):
    if code not in INDICES:
        raise ValueError('Unsupported STOXX total return index')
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
