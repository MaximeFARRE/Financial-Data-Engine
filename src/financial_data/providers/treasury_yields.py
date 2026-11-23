"""U.S. Treasury nominal and real constant-maturity par yields."""

import csv
from datetime import date, datetime
from io import StringIO
from urllib.parse import urlencode
from xml.etree import ElementTree

NOMINAL = {'1M': ('1 Mo', 'BC_1MONTH'), '2M': ('2 Mo', 'BC_2MONTH'),
           '3M': ('3 Mo', 'BC_3MONTH'), '4M': ('4 Mo', 'BC_4MONTH'),
           '6M': ('6 Mo', 'BC_6MONTH'), '1Y': ('1 Yr', 'BC_1YEAR'),
           '2Y': ('2 Yr', 'BC_2YEAR'), '3Y': ('3 Yr', 'BC_3YEAR'),
           '5Y': ('5 Yr', 'BC_5YEAR'), '7Y': ('7 Yr', 'BC_7YEAR'),
           '10Y': ('10 Yr', 'BC_10YEAR'), '20Y': ('20 Yr', 'BC_20YEAR'),
           '30Y': ('30 Yr', 'BC_30YEAR')}
REAL = {x + 'Y': (x + ' YR', 'TC_' + x + 'YEAR') for x in ('5', '7', '10', '20', '30')}


def fetch(code, start, request):
    kind, sep, maturity = code.partition('/')
    fields = {'nominal': NOMINAL, 'real': REAL}.get(kind)
    if not sep or fields is None or maturity not in fields:
        raise ValueError('Unsupported Treasury yield curve or maturity')
    column, element = fields[maturity]
    first = '1990-01-01' if kind == 'nominal' else '2003-01-01'
    start = start or first
    start_year = date.fromisoformat(start).year
    rows = []
    if start_year <= 2024:
        name = 'yield-curve-rates-1990-2024.csv' if kind == 'nominal' else 'par-real-yield-curve-rates-2003-2024.csv'
        data = request('https://home.treasury.gov/system/files/276/' + name).decode('utf-8-sig')
        reader = csv.DictReader(StringIO(data))
        if not reader.fieldnames or not {'Date', column}.issubset(reader.fieldnames):
            raise ValueError('Invalid Treasury yield archive')
        for row in reader:
            day = datetime.strptime(row['Date'], '%m/%d/%y').date().isoformat()
            if day >= start:
                raw = row[column].strip()
                rows.append({'observation_date': day, 'value': None if raw in ('', 'N/A') else float(raw), 'status': None})
    feed = 'daily_treasury_yield_curve' if kind == 'nominal' else 'daily_treasury_real_yield_curve'
    atom = '{http://www.w3.org/2005/Atom}'
    meta = '{http://schemas.microsoft.com/ado/2007/08/dataservices/metadata}'
    data_ns = '{http://schemas.microsoft.com/ado/2007/08/dataservices}'
    for year in range(max(2025, start_year), date.today().year + 1):
        url = 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?' + urlencode({'data': feed, 'field_tdr_date_value': year})
        root = ElementTree.fromstring(request(url))
        if root.tag != atom + 'feed':
            raise ValueError('Invalid Treasury yield feed')
        entries = root.findall(atom + 'entry')
        if not entries and year < date.today().year:
            raise ValueError('Missing Treasury yield year')
        for entry in entries:
            props = entry.find('.//' + meta + 'properties')
            if props is None:
                raise ValueError('Invalid Treasury yield observation')
            day_node, value_node = props.find(data_ns + 'NEW_DATE'), props.find(data_ns + element)
            if day_node is None or value_node is None:
                raise ValueError('Missing Treasury yield date or maturity')
            day = date.fromisoformat(day_node.text[:10]).isoformat()
            if int(day[:4]) != year:
                raise ValueError('Treasury yield returned an unexpected year')
            if day >= start:
                raw = value_node.text
                rows.append({'observation_date': day, 'value': None if raw is None else float(raw), 'status': None})
    if not rows:
        raise ValueError('Treasury returned no yield observations')
    return {'frequency': 'D', 'unit': 'percent per annum', 'observations': rows}
