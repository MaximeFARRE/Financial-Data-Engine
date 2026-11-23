"""Daily closing levels for selected Cboe volatility indices."""

import csv
from datetime import datetime
from io import StringIO


_COLUMNS = {"VIX": "CLOSE", "VIX3M": "CLOSE", "VIX9D": "CLOSE", "VVIX": "VVIX"}


def fetch(code, start, request):
    if code not in _COLUMNS:
        raise ValueError("Unsupported Cboe index")
    url = f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{code}_History.csv"
    reader = csv.DictReader(StringIO(request(url).decode("utf-8-sig")))
    if not reader.fieldnames or not {"DATE", _COLUMNS[code]}.issubset(reader.fieldnames):
        raise ValueError("Unexpected Cboe CSV response")
    prices = []
    for row in reader:
        day = datetime.strptime(row["DATE"].strip(), "%m/%d/%Y").date().isoformat()
        if start and day < start:
            continue
        prices.append(dict(session_date=day, open=None, high=None, low=None,
                           close=float(row[_COLUMNS[code]]), volume=None, adjusted_close=None, quality=None))
    return {"prices": prices}


# Historical volume put/call ratios; these are not ratios of open interest.
_PC_FILES = {'TOTAL': ('totalpcarchive.csv', 'totalpc.csv', 1),
             'INDEX': ('indexpcarchive.csv', 'indexpc.csv', 2),
             'EQUITY': ('equitypcarchive.csv', 'equitypc.csv', 3),
             'ETP': (None, 'etppc.csv', None),
             'SPX': (None, 'spxpc.csv', None)}
_PC_NAMES = {'TOTAL': 'TOTAL PUT/CALL RATIO', 'INDEX': 'INDEX PUT/CALL RATIO',
             'EQUITY': 'EQUITY PUT/CALL RATIO', 'ETP': 'EXCHANGE TRADED PRODUCTS PUT/CALL RATIO',
             'SPX': 'SPX + SPXW + SPXO PUT/CALL RATIO'}
_PC_ROOT = 'https://cdn.cboe.com/resources/options/volume_and_call_put_ratios/'


def fetch_put_call(code, start, request):
    """Read frozen Cboe archives; daily observations after 2019 are separate."""
    if code not in _PC_FILES:
        raise ValueError('Unsupported Cboe put/call ratio')
    old, recent, legacy_column = _PC_FILES[code]
    files = []
    if legacy_column is not None:
        files.extend([('pcratioarchive.csv', legacy_column, None, '2003-12-31'),
                      (old, 4, '2004-01-01', '2006-10-31')])
    files.append((recent, 1 if code == 'SPX' else 4, '2006-11-01', '2019-10-04'))
    observations = []
    missing = 0
    for filename, col, low, high in files:
        if start and high and start > high:
            continue
        csv_rows = csv.reader(StringIO(request(_PC_ROOT + filename).decode('latin-1')))
        found = False
        for row in csv_rows:
            if not row:
                continue
            try:
                day = datetime.strptime(row[0].strip(), '%m/%d/%Y').date().isoformat()
            except ValueError:
                continue
            found = True
            if (start and day < start) or (low and day < low) or (high and day > high):
                continue
            if len(row) <= col:
                if filename == 'pcratioarchive.csv':
                    missing += 1
                    continue
                raise ValueError('Incomplete Cboe put/call row')
            raw = row[col].strip()
            if not raw or raw.upper() in ('N/A', 'NA'):
                missing += 1
                continue
            value = float(raw)
            if value < 0:
                raise ValueError('Invalid Cboe put/call ratio')
            observations.append({'observation_date': day, 'value': value, 'status': filename})
        if not found:
            raise ValueError('Cboe put/call archive has no dated rows')
    if code != 'SPX':
        from datetime import timedelta
        from zoneinfo import ZoneInfo
        latest_closed_day = datetime.now(ZoneInfo('America/New_York')).date() - timedelta(days=1)
        for offset in range(7):
            day = (latest_closed_day - timedelta(days=offset)).isoformat()
            item = fetch_put_call_day(code, day, request)
            if item is not None:
                if not start or day >= start:
                    observations.append(item)
                break
        else:
            raise ValueError('No recent closed Cboe session found')
    return {'frequency': 'D', 'unit': 'put volume / call volume', 'observations': observations,
            'quality': {'missing_ratio_rows': missing,
                        'coverage': 'archives through 2019-10-04; recent days only when collected or explicitly backfilled'}}


def fetch_put_call_day(code, day, request):
    """Read one closed session from Cboe's dated daily statistics page."""
    import re
    from datetime import date
    if code not in _PC_NAMES:
        raise ValueError('Unsupported Cboe put/call ratio')
    day = date.fromisoformat(day).isoformat()
    url = 'https://www.cboe.com/markets/us/options/market-statistics/daily/?dt=' + day
    html = request(url).decode('utf-8').replace('\\"', '"')
    selected = re.findall(r'"selectedDate":"(\d{4}-\d{2}-\d{2})"', html)
    if len(selected) != 1 or selected[0] != day:
        raise ValueError('Cboe daily statistics date could not be verified')
    if '"optionsData":null' in html:
        return None
    if '"optionsData":{' not in html:
        raise ValueError('Cboe daily statistics are missing')
    matches = re.findall(r'"name":"' + re.escape(_PC_NAMES[code]) + r'","value":"([^"<>]+)"', html)
    if len(matches) != 1:
        raise ValueError('Cboe daily ratio missing or ambiguous')
    try:
        value = float(matches[0])
    except ValueError:
        raise ValueError('Invalid Cboe daily ratio') from None
    if value < 0:
        raise ValueError('Invalid Cboe daily ratio')
    return {'observation_date': day, 'value': value, 'status': 'Cboe daily statistics'}
