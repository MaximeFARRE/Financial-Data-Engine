"""CNN Fear & Greed historical score via a maintained third-party mirror."""

import csv
from datetime import date
from io import StringIO
import math

URL = 'https://raw.githubusercontent.com/whit3rabbit/fear-greed-data/main/fear-greed.csv'


def fetch(code, start, request):
    if code != 'fear_and_greed':
        raise ValueError('Unsupported CNN indicator')
    reader = csv.DictReader(StringIO(request(URL).decode('utf-8-sig')))
    if not reader.fieldnames or not {'Date', 'Fear Greed', 'Rating'}.issubset(reader.fieldnames):
        raise ValueError('Invalid CNN mirror CSV')
    rows = []
    latest = None
    for item in reader:
        day = date.fromisoformat(item['Date']).isoformat()
        value = float(item['Fear Greed'])
        if not math.isfinite(value) or not 0 <= value <= 100:
            raise ValueError('Invalid CNN Fear & Greed score')
        latest = max(latest, day) if latest else day
        if not start or day >= start:
            segment = 'third-party compiled pre-2021' if day < '2021-02-01' else 'third-party mirror of CNN'
            rows.append({'observation_date': day, 'value': value,
                         'status': segment + '; rating=' + item['Rating'].strip()})
    if latest is None:
        raise ValueError('CNN mirror has no observations')
    return {'frequency': 'D', 'unit': 'index points (0-100)', 'observations': rows,
            'quality': {'mirror_latest_observation': latest}}
