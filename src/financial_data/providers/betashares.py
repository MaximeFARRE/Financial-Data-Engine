"""Issuer-published daily total-return levels for selected Australian ETFs."""

import csv
from datetime import date, datetime
from io import StringIO
from zoneinfo import ZoneInfo

# Name and whether the issuer describes the fund as AUD currency hedged.
FUNDS = {
    'BGBL': ('Global Shares ETF', False),
    'HGBL': ('Global Shares Currency Hedged ETF', True),
    'NDQ': ('Nasdaq 100 ETF', False),
    'HNDQ': ('Nasdaq 100 Currency Hedged ETF', True),
    'A200': ('Australia 200 ETF', False),
    'QAU': ('Gold Bullion Currency Hedged ETF', True),
    'OOO': ('Crude Oil Index Currency Hedged Complex ETF', True),
    'GGUS': ('Geared US Equities Currency Hedged Complex ETF', True),
    'WBND': ('Global Aggregate Bond Currency Hedged ETF', True),
}


def fetch(code, start, request):
    if code not in FUNDS:
        raise ValueError('Unsupported Betashares fund')
    url = 'https://www.betashares.com.au/wp-admin/admin-ajax.php?action=fund_nav_csv&ticker=' + code
    reader = csv.DictReader(StringIO(request(url).decode('utf-8-sig')))
    if not reader.fieldnames or not {'Fund', 'Date', 'Total Fund Return'}.issubset(reader.fieldnames):
        raise ValueError('Unexpected Betashares CSV response')
    rows = []
    found = False
    today = datetime.now(ZoneInfo('Australia/Sydney')).date()
    for row in reader:
        if row['Fund'] != code:
            raise ValueError('Betashares returned a different fund')
        day = date.fromisoformat(row['Date'])
        value = float(row['Total Fund Return'])
        if value <= 0:
            raise ValueError('Invalid Betashares total return level')
        found = True
        # A same-day NAV may still be preliminary; wait until the next Sydney day.
        if day >= today or (start and day.isoformat() < start):
            continue
        rows.append({'observation_date': day.isoformat(), 'value': value, 'status': None})
    if not found:
        raise ValueError('Betashares returned no fund history')
    return {'frequency': 'D', 'unit': 'index points', 'observations': rows}
