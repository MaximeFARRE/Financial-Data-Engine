"""Daily gross or net total-return index levels from MSCI's public service."""

from datetime import date, datetime
import json
import re
from urllib.parse import urlencode


def fetch(code, start, request):
    parts = code.split('/') if isinstance(code, str) else []
    if len(parts) != 3 or not re.fullmatch(r'\d+', parts[0]) or parts[1] not in ('NETR', 'GRTR', 'DHED') or parts[2] not in ('USD', 'EUR'):
        raise ValueError('MSCI code must be INDEX/NETR-or-GRTR-or-DHED/USD-or-EUR')
    index, variant, currency = parts
    if variant == 'DHED' and (index not in ('124086', '124066') or currency != 'EUR'):
        raise ValueError('Unsupported MSCI hedged index or currency')
    first = max(date.fromisoformat(start) if start else date(1997, 1, 1), date(1997, 1, 1))
    params = {'index_codes': index, 'index_variant': variant, 'currency_symbol': currency,
              'data_frequency': 'DAILY', 'start_date': first.strftime('%Y%m%d'),
              'end_date': date.today().strftime('%Y%m%d')}
    url = 'https://app2.msci.com/products/service/index/indexmaster/getLevelDataForGraph?' + urlencode(params)
    data = json.loads(request(url))
    if data.get('error_message'):
        raise ValueError('MSCI rejected the index request')
    if str(data.get('msci_index_code')) != index or data.get('index_variant_type') != variant or data.get('ISO_currency_symbol') != currency:
        raise ValueError('MSCI returned a different index, return variant or currency')
    levels = (data.get('indexes') or {}).get('INDEX_LEVELS')
    if not isinstance(levels, list):
        raise ValueError('MSCI index levels missing')
    rows = []
    for item in levels:
        day = datetime.strptime(str(item['calc_date']), '%Y%m%d').date().isoformat()
        value = item['level_eod']
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))):
            raise ValueError('Invalid MSCI index level')
        if not start or day >= start:
            rows.append({'observation_date': day, 'value': value, 'status': None})
    if not rows and not start:
        raise ValueError('MSCI returned no history')
    return {'frequency': 'D', 'unit': 'index points', 'observations': rows}
