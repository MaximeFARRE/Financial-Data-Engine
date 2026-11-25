"""Resolve ISINs using OpenFIGI's public identifier mapping service."""

import json
import re


def us_etf_ticker(isin, request):
    if not isinstance(isin, str) or not re.fullmatch(r'[A-Z]{2}[A-Z0-9]{9}[0-9]', isin):
        raise ValueError('Invalid ISIN')
    data = json.loads(request('https://api.openfigi.com/v3/mapping',
                              payload=[{'idType': 'ID_ISIN', 'idValue': isin}]))
    if not isinstance(data, list) or len(data) != 1 or not isinstance(data[0], dict):
        raise ValueError('Invalid OpenFIGI mapping response')
    if data[0].get('error'):
        raise RuntimeError('OpenFIGI could not resolve the ISIN')
    candidates = data[0].get('data', [])
    if not isinstance(candidates, list):
        raise ValueError('Invalid OpenFIGI mapping candidates')
    # State Street publishes fund-level USD NAV, not exchange-specific prices.
    # Restrict the mapping to US composite ETPs; multiple tickers are ambiguous.
    tickers = sorted({row.get('ticker') for row in candidates if isinstance(row, dict)
                      and row.get('exchCode') == 'US' and row.get('securityType') == 'ETP'
                      and isinstance(row.get('ticker'), str) and re.fullmatch(r'[A-Z][A-Z0-9]{0,9}', row['ticker'])})
    if not tickers:
        raise LookupError('No supported US ETF found for this ISIN')
    if len(tickers) != 1:
        raise ValueError('Ambiguous ISIN: multiple US ETF tickers: ' + ', '.join(tickers))
    return tickers[0]


def unique_us_etf_ticker(ticker, request):
    """Require an unqualified ticker to identify one share class worldwide."""
    data = json.loads(request('https://api.openfigi.com/v3/mapping',
                              payload=[{'idType': 'TICKER', 'idValue': ticker}]))
    if not isinstance(data, list) or len(data) != 1 or not isinstance(data[0], dict):
        raise ValueError('Invalid OpenFIGI mapping response')
    if data[0].get('error'):
        raise RuntimeError('OpenFIGI could not resolve the ticker')
    candidates = data[0].get('data', [])
    if not isinstance(candidates, list):
        raise ValueError('Invalid OpenFIGI mapping candidates')
    if len(candidates) >= 100:
        raise ValueError('Ticker mapping may be incomplete; specify a provider or an ISIN')
    exact = [row for row in candidates if isinstance(row, dict) and row.get('ticker') == ticker]
    if not exact:
        raise LookupError('Ticker not found in OpenFIGI')
    if any(not row.get('shareClassFIGI') for row in exact):
        raise ValueError('Ticker identity cannot be established; specify a provider or an ISIN')
    if len({row['shareClassFIGI'] for row in exact}) != 1:
        raise ValueError('Ambiguous ticker; specify a provider or an ISIN')
    if not any(row.get('exchCode') == 'US' and row.get('securityType') == 'ETP' for row in exact):
        raise LookupError('No supported US ETF found for this ticker')
    return ticker
