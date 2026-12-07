"""Amundi product-page historical adjusted NAV and benchmark levels."""
from datetime import datetime, timezone
import math
import re

URL = 'https://www.amundietf.fr/mapi/ProductAPI/getProductsData'
PRODUCTS = {'FR0010342592': 'LQQ', 'FR0010755611': 'CL2'}
FIELDS = {'adjusted_nav': 'countervalorisedAdjustedNAV', 'benchmark': 'adjustedBenchPrice'}
CONTEXT = {'countryCode': 'FRA', 'countryName': 'France', 'googleCountryCode': 'FR',
           'domainName': 'www.amundietf.fr', 'bcp47Code': 'fr-FR', 'languageName': 'French',
           'languageCode': 'fr', 'userProfileName': 'INSTIT', 'userProfileSlug': 'instit'}


def parse_code(code):
    parts = code.split('/') if isinstance(code, str) else []
    if len(parts) == 2 and parts[0] in PRODUCTS:
        isin, field = parts
        currency = 'EUR'
    elif len(parts) == 3:
        isin, field, currency = parts
    else:
        raise ValueError('Unsupported Amundi product or historical field')
    if not re.fullmatch(r'[A-Z]{2}[A-Z0-9]{9}[0-9]', isin) or field not in FIELDS or currency not in ('EUR', 'USD', 'GBP'):
        raise ValueError('Unsupported Amundi product, historical field or currency')
    return isin, field, currency


def fetch(code, start, request):
    import json
    isin, field, currency = parse_code(code)
    indicator = FIELDS[field]
    payload = {'context': CONTEXT, 'productIds': [isin], 'productType': 'PRODUCT',
               'characteristics': [], 'metrics': [], 'historics': [
                   {'indicator': indicator, 'startDate': '1000-01-01T00:00:00.000Z',
                    'endDate': '2050-01-01T00:00:00.000Z'}]}
    data = json.loads(request(URL, payload=payload))
    products = data.get('products') or []
    if len(products) != 1 or products[0].get('productId') != isin:
        raise ValueError('Amundi returned a different or missing product')
    if products[0].get('currencies', {}).get('CURRENCY') != currency:
        raise ValueError('Amundi share class currency changed')
    series = [h for h in products[0].get('historics', []) if h.get('indicator') == indicator]
    if len(series) != 1 or not isinstance(series[0].get('historicalData'), list):
        raise ValueError('Amundi historical field missing')
    rows = []
    excluded_zeros = 0
    for item in series[0]['historicalData']:
        ts, value = item.get('date'), item.get('data')
        if not isinstance(ts, (int, float)) or isinstance(ts, bool) or not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            raise ValueError('Invalid Amundi observation')
        if value == 0 and field == 'benchmark':
            excluded_zeros += 1
            continue
        if value <= 0:
            raise ValueError('Invalid Amundi observation')
        day = datetime.fromtimestamp(ts / 1000, tz=timezone.utc).date().isoformat()
        if not start or day >= start:
            rows.append({'observation_date': day, 'value': float(value), 'status': None})
    if not rows and not start:
        raise ValueError('Amundi returned no observations')
    result = {'frequency': 'D', 'unit': 'index points', 'observations': rows}
    if excluded_zeros:
        result['quality'] = {'zero_benchmark_rows_excluded': excluded_zeros}
    return result
