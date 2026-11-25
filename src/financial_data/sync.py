"""Explicit per-series synchronization with bounded retries and transactional writes."""

from datetime import date, datetime, timedelta, timezone
import json
import time
import os
import requests

import pandas as pd

from . import database, validate
from .api import metadata, search_catalog
from .providers import alpha_vantage, bis, cboe, cnn, dbnomics, ecb, eia, euronext, eurostat, frankfurter, fred, insee, ken_french, msci, ny_fed, openfigi, pink_sheet, ssga, stockquote, stooq, stoxx, treasury_fiscal, treasury_yields, world_bank

PROVIDERS = {"fred": fred.fetch, "ecb": ecb.fetch, "bis": bis.fetch, "eia": eia.fetch, "insee": insee.fetch, "ken_french": ken_french.fetch, "alpha_vantage": alpha_vantage.fetch, "dbnomics": dbnomics.fetch, "stooq": stooq.fetch, "ssga": ssga.fetch, "cboe": cboe.fetch, "world_bank": world_bank.fetch, "treasury_fiscal": treasury_fiscal.fetch, "treasury_yields": treasury_yields.fetch, "eurostat": eurostat.fetch, "ny_fed": ny_fed.fetch, "frankfurter": frankfurter.fetch}
PROVIDERS.update({'cnn_mirror': cnn.fetch, 'cboe_put_call': cboe.fetch_put_call})
PROVIDERS['pink_sheet'] = pink_sheet.fetch
PROVIDERS['fred_public'] = fred.fetch_public
PROVIDERS['euronext'] = euronext.fetch
PROVIDERS['msci'] = msci.fetch
PROVIDERS['stockquote'] = stockquote.fetch
PROVIDERS['stoxx'] = stoxx.fetch
_last_request = 0.0


def _request(url, *, payload=None):
    global _last_request
    for attempt in range(3):
        interval = 2.1 if url.startswith("https://api.insee.fr/") else 0.55
        time.sleep(max(0, interval - (time.monotonic() - _last_request)))
        _last_request = time.monotonic()
        try:
            agent = requests.utils.default_user_agent() if url.startswith("https://fred.stlouisfed.org/") else "financial-data-engine/0.0.1"
            response = (requests.get(url, headers={"User-Agent": agent}, timeout=30) if payload is None else
                        requests.post(url, json=payload, headers={"User-Agent": agent}, timeout=30))
        except requests.RequestException:
            raise RuntimeError("Provider connection failed") from None
        if 200 <= response.status_code < 300:
            return response.content
        if response.status_code not in (429, 503) or attempt == 2:
            raise RuntimeError(f"Provider HTTP error {response.status_code}") from None
        delay = response.headers.get("Retry-After", "")
        if delay and not delay.isdigit():
            from email.utils import parsedate_to_datetime
            try:
                retry_at = parsedate_to_datetime(delay)
                delay = str(max(0, int((retry_at - datetime.now(timezone.utc)).total_seconds()) + 1))
            except (TypeError, ValueError, OverflowError):
                raise RuntimeError("Invalid provider Retry-After") from None
        if delay.isdigit() and int(delay) > 60:
            raise RuntimeError("Provider requested a retry after more than 60 seconds")
        time.sleep(int(delay) if delay.isdigit() else 2 ** attempt)


def ensure(identifier, *, provider=None, full=False):
    """Find or register one unambiguous series, sync it and describe stored data."""
    import re
    if not isinstance(identifier, str) or not identifier.strip():
        raise ValueError("An instrument or series identifier is required")
    if provider is not None and (not isinstance(provider, str) or provider not in PROVIDERS):
        raise ValueError("Unsupported provider")
    if not isinstance(full, bool):
        raise ValueError("full must be a boolean")
    identifier = identifier.strip()
    # An exact local series ID is authoritative; provider codes can be shared.
    with database.connect() as con:
        exact = con.execute("SELECT series_id, provider FROM series WHERE lower(series_id)=lower(?)", [identifier]).fetchall()
        registered = con.execute("SELECT series_id, provider FROM series WHERE lower(provider_code)=lower(?) OR lower(json_extract_string(metadata, '$.isin'))=lower(?)", [identifier, identifier]).fetchall()
    if len(exact) > 1:
        raise ValueError("Ambiguous series ID: " + ", ".join(sorted(row[0] for row in exact)))
    if exact:
        if provider and exact[0][1] != provider:
            raise ValueError("The series does not belong to the requested provider")
        series_id = exact[0][0]
    else:
        catalog = search_catalog()
        matches = catalog[(catalog['series_id'].str.lower() == identifier.lower()) | (catalog['provider_code'].str.lower() == identifier.lower())]
        choices = {sid: source for sid, source in registered if provider is None or source == provider}
        for item in matches.itertuples():
            if provider is None or item.provider == provider:
                choices.setdefault(item.series_id, item.provider)
        if len(choices) > 1:
            raise ValueError("Ambiguous identifier; specify an exact series ID: " + ", ".join(sorted(choices)))
        if choices:
            if provider is None and re.fullmatch(r'[A-Za-z][A-Za-z0-9]{0,9}', identifier) and next(iter(choices.values())) == 'ssga':
                openfigi.unique_us_etf_ticker(identifier.upper(), _request)
            series_id = next(iter(choices))
            if not any(row[0] == series_id for row in registered):
                register_catalog(series_id)
        else:
            ticker = identifier.upper()
            if re.fullmatch(r'[A-Z]{2}[A-Z0-9]{9}[0-9]', ticker):
                if provider not in (None, 'ssga'):
                    raise LookupError("ISIN discovery is currently supported only for State Street NAV")
                ticker = openfigi.us_etf_ticker(ticker, _request)
                # A mapped ticker can already be registered, and must not create a duplicate.
                return ensure(ticker, provider=provider or 'ssga', full=full)
            if provider not in (None, 'ssga') or not re.fullmatch(r'[A-Z][A-Z0-9]{0,9}', ticker):
                raise LookupError("Instrument not found among supported providers")
            if provider is None:
                openfigi.unique_us_etf_ticker(ticker, _request)
            series_id = 'SSGA_' + ticker + '_NAV'
            try:
                register_ssga_nav(series_id, ticker)
            except RuntimeError as exc:
                if str(exc) == 'Provider HTTP error 404':
                    raise LookupError("ETF not found at State Street") from None
                raise
    info = metadata(series_id)
    table, day, value = ('prices', 'session_date', 'close') if info['kind'] == 'market' else ('observations', 'observation_date', 'value')
    with database.connect() as con:
        initial = con.execute(f"SELECT 1 FROM {table} WHERE series_id = ? AND {value} IS NOT NULL LIMIT 1", [series_id]).fetchone() is None
    result = sync(series_id, full=full or initial)[0]
    if result['status'] != 'success':
        raise RuntimeError(f"Synchronization failed for {series_id}: {result.get('error', 'unknown error')}")
    with database.connect() as con:
        first, last, count = con.execute(f"""SELECT min({day}), max({day}), count(*) FROM (
            SELECT {day}, {value} FROM {table} WHERE series_id = ?
            QUALIFY row_number() OVER (PARTITION BY {day} ORDER BY fetched_at DESC, id DESC) = 1
        ) WHERE {value} IS NOT NULL""", [series_id]).fetchone()
    if not count:
        raise RuntimeError(f"No observations downloaded for {series_id}")
    return {'series_id': series_id, 'provider': info['provider'], 'provider_code': info['provider_code'],
            'kind': info['kind'], 'value_kind': info['value_kind'], 'unit': info['unit'],
            'currency': info['currency'], 'adjustment': info['adjustment'],
            'first_date': first.isoformat(), 'last_date': last.isoformat(), 'observations': count, 'sync': result}


def register_series(series_id, name, provider, provider_code, frequency, unit, metadata=None):
    """Register an explicitly defined macro series before synchronization."""
    if provider not in ("fred", "ecb", "bis"):
        raise ValueError("Macro providers: fred, ecb, bis")
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, provider_code, frequency, unit)):
        raise ValueError("Series id, name, provider code, frequency and unit are required")
    database.write_series(dict(series_id=series_id, name=name, kind="macro", provider=provider,
                               provider_code=provider_code, frequency=frequency, unit=unit, metadata=metadata))


def register_catalog(series_id):
    """Select one bundled catalog series for subsequent synchronization."""
    if not isinstance(series_id, str) or not series_id:
        raise ValueError("A catalog series identifier is required")
    matches = search_catalog()
    matches = matches[matches["series_id"] == series_id]
    if len(matches) != 1:
        raise KeyError(f"Unknown catalog series: {series_id}")
    item = matches.iloc[0]
    if item.provider == "cboe":
        register_cboe_series(item.series_id, item.provider_code)
        return
    if item.provider == "treasury_yields":
        register_treasury_yield(item.series_id, item.provider_code)
        return
    if item.provider == "ken_french":
        register_french_series(item.series_id, item.provider_code)
        return
    if item.provider == "ssga":
        _register_ssga_nav(item.series_id, item.provider_code, json.loads(item.source_definition))
        return
    if item.provider == 'cnn_mirror':
        register_fear_greed(item.series_id)
        return
    if item.provider == 'cboe_put_call':
        register_cboe_put_call(item.series_id, item.provider_code)
        return
    if item.provider == 'pink_sheet':
        database.write_series(dict(series_id=item.series_id, name=item['name'], kind='macro',
            provider='pink_sheet', provider_code=item.provider_code, frequency='M', unit=item.unit,
            metadata={'source_url': pink_sheet.PAGE, 'category': item.category,
                      'period': 'monthly average', 'publication_time': 'unknown'}))
        return
    if item.provider == 'eurostat':
        definition = json.loads(item.source_definition)
        database.write_series(dict(series_id=item.series_id, name=item['name'], kind='macro',
            provider='eurostat', provider_code=item.provider_code, frequency=item.frequency, unit=item.unit,
            metadata={'source_definition': definition, 'publication_time': 'unknown'}))
        return
    if item.provider in ("world_bank", "eia"):
        definition = json.loads(item.source_definition)
        source = {"world_bank": "https://data.worldbank.org/", "eia": "https://www.eia.gov/"}[item.provider]
        details = {"source_definition": definition, "source_url": source, "catalog_category": item.category,
                   "catalog_latest_observation": item.latest_observation, "publication_time": "unknown"}
        if item.provider == "world_bank":
            details["unit_verification"] = "caller" if not definition["source_unit"] else "source"
        database.write_series(dict(series_id=item.series_id, name=item['name'], kind="macro", provider=item.provider,
                                   provider_code=item.provider_code, frequency=item.frequency, unit=item.unit, metadata=details))
        return
    details = {"catalog_category": item.category, "catalog_latest_observation": item.latest_observation,
               "source_url": {"ecb": "https://data.ecb.europa.eu/", "bis": "https://data.bis.org/", "fred": "https://fred.stlouisfed.org/"}[item.provider], "publication_time": "unknown"}
    if item.source_definition:
        details.update(json.loads(item.source_definition))
    register_series(item.series_id, item['name'], item.provider, item.provider_code,
                    item.frequency, item.unit, metadata=details)




def register_stoxx_index(series_id, provider_code):
    """Register a verified STOXX net total return index."""
    if not isinstance(series_id, str) or not series_id.strip() or provider_code not in stoxx.INDICES:
        raise ValueError("A series id and supported STOXX index are required")
    name, isin = stoxx.INDICES[provider_code]
    database.write_series(dict(series_id=series_id, name=name, kind="macro", provider="stoxx",
        provider_code=provider_code, frequency="D", unit="index points", currency="EUR",
        value_kind="index level", adjustment="net total return",
        metadata={"source_url": "https://stoxx.com/index/" + provider_code + "/", "isin": isin,
                  "publication_time": "unknown"}))


def register_sp500_total_return(series_id="SP500_TOTAL_RETURN"):
    """Register the S&P 500 total-return index via the StockQuote mirror."""
    if not isinstance(series_id, str) or not series_id.strip():
        raise ValueError("A series identifier is required")
    database.write_series(dict(series_id=series_id, name="S&P 500 Total Return", kind="macro",
        provider="stockquote", provider_code="^SP500TR", frequency="D", unit="index points", currency="USD",
        value_kind="index level", adjustment="total return",
        metadata={"source_url": "https://www.stockquote.io/stocks/%5ESP500TR/history",
                  "source_type": "third-party mirror", "publication_time": "unknown"}))


def register_msci_index(series_id, name, index_code, variant="NETR", currency="USD"):
    """Register an MSCI total-return index after validating its response."""
    if not all(isinstance(item, str) and item.strip() for item in (series_id, name, index_code, variant, currency)):
        raise ValueError("MSCI index metadata is required")
    code = "/".join((index_code, variant, currency))
    data = msci.fetch(code, None, _request)
    validate.observations(data["observations"])
    database.write_series(dict(series_id=series_id, name=name, kind="macro", provider="msci",
        provider_code=code, frequency="D", unit="index points", currency=currency,
        value_kind="index level", adjustment={"NETR": "net total return", "GRTR": "gross total return"}[variant],
        metadata={"source_url": "https://www.msci.com/indexes", "publication_time": "unknown"}))


def register_euronext_index(series_id, provider_code):
    """Register a verified Euronext gross or net total return index."""
    if not isinstance(series_id, str) or not series_id.strip() or provider_code not in euronext.INDICES:
        raise ValueError("A series id and supported Euronext total return index are required")
    name, adjustment = euronext.INDICES[provider_code]
    database.write_series(dict(series_id=series_id, name=name, kind="macro", provider="euronext",
        provider_code=provider_code, frequency="D", unit="index points", currency="EUR",
        value_kind="index level", adjustment=adjustment,
        metadata={"source_url": "https://live.euronext.com/en/product/indices/" + provider_code,
                  "history": "rolling two-year download", "publication_time": "unknown"}))


def register_fred_public(series_id, provider_code):
    """Register a public FRED graph series using its current source metadata."""
    if not isinstance(series_id, str) or not series_id.strip():
        raise ValueError("A series identifier is required")
    data = fred.fetch_public(provider_code, None, _request)
    validate.observations(data["observations"])
    database.write_series(dict(series_id=series_id, name=data["definition"]["title"], kind="macro",
        provider="fred_public", provider_code=provider_code, frequency=data["frequency"], unit=data["unit"],
        metadata={"source_definition": data["definition"], "source_url": "https://fred.stlouisfed.org/series/" + provider_code,
                  "publication_time": "unknown", "vintages": "not available"}))


def register_dbnomics_series(series_id, name, provider_code, unit):
    """Register one DBnomics series, capturing its source definition for future checks."""
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, provider_code, unit)):
        raise ValueError("Series id, name, provider code and verified unit are required")
    data = dbnomics.fetch(provider_code, None, _request)
    validate.observations(data["observations"])
    database.write_series(dict(series_id=series_id, name=name, kind="macro", provider="dbnomics",
        provider_code=provider_code, frequency=data["frequency"], unit=unit,
        metadata={"source_definition": data["definition"], "unit_verification": "caller"}))


def register_eia_series(series_id, name, provider_code):
    """Register an EIA series after checking its source definition and unit."""
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, provider_code)):
        raise ValueError("Series id, name and provider code are required")
    data = eia.fetch(provider_code, None, _request)
    validate.observations(data["observations"])
    database.write_series(dict(series_id=series_id, name=name, kind="macro", provider="eia",
        provider_code=provider_code, frequency=data["frequency"], unit=data["unit"],
        metadata={"source_definition": data["definition"], "publication_time": "unknown"}))


def register_insee_series(series_id, name, dataset, measure, dimensions):
    """Register an INSEE Melodi series with all non-time dimensions specified."""
    from urllib.parse import urlencode
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, dataset, measure)) or not isinstance(dimensions, dict):
        raise ValueError("Provide an identifier, dataset, measure and dimension mapping")
    code = dataset + "/" + measure + "?" + urlencode(sorted(dimensions.items()))
    data = insee.fetch(code, None, _request)
    validate.observations(data["observations"])
    database.write_series(dict(series_id=series_id, name=name, kind="macro", provider="insee",
        provider_code=code, frequency=data["frequency"], unit=data["unit"],
        metadata={"source_definition": data["definition"], "publication_time": "unknown"}))



def register_world_bank_series(series_id, name, provider_code, unit):
    """Register a country/indicator with an explicit unit and checked definition."""
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, provider_code, unit)):
        raise ValueError("Series id, name, code and verified unit are required")
    data = world_bank.fetch(provider_code, None, _request)
    validate.observations(data["observations"])
    source_unit = data["definition"]["source_unit"]
    if source_unit and source_unit != unit:
        raise ValueError("World Bank unit differs from registered unit")
    database.write_series(dict(series_id=series_id, name=name, kind="macro", provider="world_bank",
        provider_code=provider_code, frequency="A", unit=unit,
        metadata={"source_definition": data["definition"], "unit_verification": "source" if source_unit else "caller"}))


def register_treasury_debt_series(series_id, field):
    """Register a Debt to the Penny field in USD."""
    if not isinstance(series_id, str) or not series_id.strip() or field not in treasury_fiscal.FIELDS:
        raise ValueError("Provide an identifier and supported Treasury debt field")
    database.write_series(dict(series_id=series_id, name=f"US Treasury debt: {field}", kind="macro",
        provider="treasury_fiscal", provider_code=field, frequency="irregular", unit="USD", currency="USD",
        value_kind="debt outstanding", metadata={"source": "Debt to the Penny", "publication_time": "unknown"}))


def register_treasury_yield(series_id, code):
    """Register a Treasury constant-maturity nominal or real par yield."""
    kind, sep, maturity = code.partition('/') if isinstance(code, str) else ('', '', '')
    choices = {'nominal': treasury_yields.NOMINAL, 'real': treasury_yields.REAL}
    if not isinstance(series_id, str) or not series_id.strip() or not sep or maturity not in choices.get(kind, {}):
        raise ValueError('Unsupported Treasury yield curve or maturity')
    database.write_series(dict(series_id=series_id, name=f'US Treasury {kind} par yield {maturity}',
        kind='macro', provider='treasury_yields', provider_code=code, frequency='D', unit='percent per annum',
        currency='USD', value_kind='constant maturity par yield', metadata={
            'yield_type': kind, 'publication_time': 'unknown',
            'source_url': 'https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics'}))


def register_french_series(series_id, code):
    """Register a source-reported daily factor or value-weight portfolio return."""
    if not isinstance(series_id, str) or not series_id.strip() or not isinstance(code, str):
        raise ValueError('Provide an identifier and French data series code')
    filename, sep, column = code.partition('/')
    if not sep or column not in ken_french.FILES.get(filename, ()):
        raise ValueError('Unsupported French data file or column')
    portfolio = 'Portfolios' in filename
    kind = 'portfolio daily total return' if portfolio else ('risk-free daily return' if column == 'RF' else 'long-short factor daily return')
    database.write_series(dict(series_id=series_id, name=f'Kenneth French {filename} - {column}', kind='macro',
        provider='ken_french', provider_code=code, frequency='D', unit='percent daily return', currency='USD',
        value_kind=kind, metadata={'source_url': 'https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html',
        'portfolio_weighting': 'value-weighted' if portfolio else None, 'publication_time': 'unknown',
        'revision_history': 'only corrections observed during collection', 'research_data': True}))


def register_eurostat_series(series_id, name, dataset, dimensions):
    """Register one explicitly filtered Eurostat series and its source definition."""
    from urllib.parse import urlencode
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, dataset)):
        raise ValueError("Series id, name and dataset are required")
    if not isinstance(dimensions, dict) or not dimensions or any(not isinstance(k, str) or not isinstance(v, str) for k, v in dimensions.items()):
        raise ValueError("Eurostat dimensions must map names to single codes")
    code = dataset + "?" + urlencode(sorted(dimensions.items()))
    data = eurostat.fetch(code, None, _request)
    validate.observations(data["observations"])
    database.write_series(dict(series_id=series_id, name=name, kind="macro", provider="eurostat",
        provider_code=code, frequency=data["frequency"], unit=data["unit"],
        metadata={"source_definition": data["definition"], "publication_time": "unknown"}))


def register_ny_fed_rate(series_id, rate):
    """Register an explicit NY Fed rate, percentile, volume or SOFR index field."""
    if not isinstance(series_id, str) or not series_id.strip() or not isinstance(rate, str):
        raise ValueError("Provide a series identifier and a supported field")
    _, field, unit, kind = ny_fed.definition(rate)
    if field == "percentRate":
        kind = "overnight reference rate"
    database.write_series(dict(series_id=series_id, name=f"New York Fed {rate}", kind="macro", provider="ny_fed",
        provider_code=rate, frequency="D", unit=unit, currency=None if field == "index" else "USD", value_kind=kind,
        metadata={"date_type": "effective_date", "publication_time": "unknown", "source_url": "https://www.newyorkfed.org/markets/reference-rates", "terms_url": "https://www.newyorkfed.org/privacy/termsofuse.html"}))


def register_frankfurter_ecb_rate(series_id, quote):
    """Register one ECB EUR reference exchange rate via Frankfurter."""
    import re
    if not isinstance(series_id, str) or not series_id.strip() or not isinstance(quote, str) or not re.fullmatch(r"[A-Z]{3}", quote) or quote == "EUR":
        raise ValueError("Provide an identifier and a three-letter non-EUR quote currency")
    database.write_series(dict(series_id=series_id, name=f"ECB EUR/{quote} via Frankfurter", kind="macro",
        provider="frankfurter", provider_code=f"ECB/EUR/{quote}", frequency="D", unit=f"{quote} per EUR",
        currency=quote, value_kind="reference exchange rate",
        metadata={"source": "ECB", "intermediary": "Frankfurter", "base_currency": "EUR", "publication_time": "unknown",
                  "source_url": "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html"}))

def register_price_series(series_id, name, provider_code, currency, metadata=None):
    """Register a raw daily Alpha Vantage equity series with caller-verified currency."""
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, provider_code, currency)):
        raise ValueError("Series id, name, symbol and currency are required")
    database.write_series(dict(series_id=series_id, name=name, kind="market", provider="alpha_vantage",
        provider_code=provider_code, frequency="D", unit=currency, currency=currency,
        value_kind="price", adjustment="raw", metadata=metadata))


def _register_ssga_nav(series_id, ticker, definition):
    if not isinstance(series_id, str) or not series_id.strip():
        raise ValueError('Provide a series identifier')
    database.write_series(dict(series_id=series_id, name=definition['fund_name'], kind='market',
        provider='ssga', provider_code=ticker, frequency='D', unit='USD', currency='USD',
        value_kind='fund NAV', adjustment='unadjusted NAV', metadata={'source_definition': definition,
        'close_field': 'fund NAV, not exchange price', 'distribution_adjustment': 'none',
        'split_adjustment': 'none', 'source_url': 'https://www.ssga.com/us/en/intermediary/etfs',
        'publication_time': 'unknown'}))


def register_ssga_nav(series_id, ticker):
    """Register an official State Street US ETF NAV after checking its workbook."""
    data = ssga.fetch(ticker, None, _request)
    validate.prices(data['prices'])
    _register_ssga_nav(series_id, ticker, data['definition'])



def register_stooq_series(series_id, name, provider_code, currency):
    """Register a Stooq instrument with an explicitly unspecified adjustment."""
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, provider_code, currency)):
        raise ValueError("Series id, name, Stooq symbol and currency are required")
    database.write_series(dict(series_id=series_id, name=name, kind="market", provider="stooq",
        provider_code=provider_code, frequency="D", unit=currency, currency=currency,
        value_kind="price", adjustment="unknown", metadata={"currency_verification": "caller"}))


def register_cboe_series(series_id, provider_code):
    """Register a Cboe volatility index as closing levels in index points."""
    if not isinstance(series_id, str) or not series_id.strip() or provider_code not in ("VIX", "VIX3M", "VIX9D", "VVIX"):
        raise ValueError("Provide an identifier and one of VIX, VIX3M, VIX9D or VVIX")
    database.write_series(dict(series_id=series_id, name=f"Cboe {provider_code}", kind="market", provider="cboe",
        provider_code=provider_code, frequency="D", unit="index points", value_kind="implied volatility index",
        adjustment="not applicable", metadata={"fields": "daily closing level", "publication_time": "unknown"}))


def register_fear_greed(series_id='CNN_FEAR_GREED'):
    """Register the CNN score distributed by a third-party historical mirror."""
    if not isinstance(series_id, str) or not series_id.strip():
        raise ValueError('Provide a series identifier')
    database.write_series(dict(series_id=series_id, name='CNN Fear & Greed Index (third-party mirror)',
        kind='macro', provider='cnn_mirror', provider_code='fear_and_greed', frequency='D',
        unit='index points (0-100)', value_kind='market sentiment score', metadata={
            'source_url': cnn.URL, 'original_source': 'CNN',
            'history': 'before 2021-02-01: third-party compiled archive; later: third-party CNN mirror',
            'publication_time': 'unknown', 'vintage_history': 'not available'}))


def register_cboe_put_call(series_id, code):
    """Register a Cboe volume put/call ratio; SPX historical definition differs from modern SPX aggregate."""
    if not isinstance(series_id, str) or not series_id.strip() or code not in cboe._PC_FILES:
        raise ValueError('Provide a series identifier and supported Cboe ratio')
    database.write_series(dict(series_id=series_id, name=f'Cboe {code} put/call volume ratio',
        kind='macro', provider='cboe_put_call', provider_code=code, frequency='D',
        unit='put volume / call volume', value_kind='options volume put/call ratio', metadata={
            'source_url': 'https://www.cboe.com/us/options/market_statistics/historical_data/',
            'coverage': 'archives to 2019-10-04; later dates only when collected or explicitly backfilled',
            'publication_time': 'unknown', 'note': 'Cboe scope and product definitions may change over time'}))


def backfill_cboe_put_call(series_id, start, end):
    """Explicitly retrieve dated Cboe daily pages, one request per calendar day."""
    from zoneinfo import ZoneInfo
    try:
        first, last = date.fromisoformat(start), date.fromisoformat(end)
    except (TypeError, ValueError):
        raise ValueError('start and end must be YYYY-MM-DD dates') from None
    if first < date(2019, 10, 7) or last < first or last >= datetime.now(ZoneInfo('America/New_York')).date():
        raise ValueError('Use a closed date range starting on or after 2019-10-07')
    info = metadata(series_id)
    if info['provider'] != 'cboe_put_call' or info['provider_code'] == 'SPX':
        raise ValueError('Backfill requires a supported Cboe total, index, equity or ETP ratio')
    started = datetime.now(timezone.utc)
    rows = cboe.fetch_put_call_range(info['provider_code'], first, last, _request)
    quality = validate.observations(rows)
    quality['coverage'] = 'explicit Cboe daily-page date range; no calendar completeness guarantee'
    fetched = datetime.now(timezone.utc)
    log = dict(series_id=series_id, provider='cboe_put_call', started_at=started, finished_at=fetched,
               status='success', last_date=max((row['observation_date'] for row in rows), default=None), quality=quality)
    records = [{**row, 'series_id': series_id, 'fetched_at': fetched} for row in rows]
    counts = database.write_sync(records, log)
    return {'series_id': series_id, 'status': 'success', **counts, 'quality': quality}

def search_fred(query, limit=100, offset=0):
    """Search FRED's remote catalog; results are not registered automatically."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("A search query is required")
    if type(limit) is not int or not 1 <= limit <= 1000 or type(offset) is not int or offset < 0:
        raise ValueError("FRED limit must be 1..1000 and offset non-negative")
    return fred.search(query, limit, offset, _request)


def search_ecb(dataset, key):
    """Discover ECB series matching an explicit SDMX dimension key."""
    if not isinstance(dataset, str) or not isinstance(key, str):
        raise ValueError("Provide an ECB dataset and a dimension key")
    return ecb.discover(dataset, key, _request)


def search_dbnomics(provider, dataset, query="", limit=100, offset=0):
    """Browse a DBnomics dataset without downloading observations."""
    if not all(isinstance(x, str) for x in (provider, dataset, query)):
        raise ValueError("Provider, dataset and query must be strings")
    if type(limit) is not int or not 1 <= limit <= 1000 or type(offset) is not int or offset < 0:
        raise ValueError("Limit must be 1..1000 and offset non-negative")
    return dbnomics.discover(provider, dataset, query, limit, offset, _request)


def insee_dimensions(dataset):
    """Discover dimensions, measures and codes for an INSEE Melodi dataset."""
    return insee.dimensions(dataset, _request)


def sync(series=None, full=False, *, due_only=False):
    """Sync selected series, or all registered series. Optionally check only due series."""
    if full and due_only:
        raise ValueError("full and due_only cannot be combined")
    with database.sync_lock():
        return _sync(series, full, due_only)


def _series_due(frequency, status, finished, today):
    # Observation frequency differs from publication timing. Check slow releases weekly.
    days = 7 if frequency in ("M", "Q", "S", "A", "SA") else 1
    return status != "success" or finished is None or (today - finished.astimezone().date()).days >= days


def _window(rows, field, start, end):
    return [row for row in rows if (not start or start <= row[field]) and row[field] <= end]


def _sync(series, full, due_only):
    today = date.today()
    end = today.isoformat()
    if series is None:
        with database.connect() as con:
            series = [row[0] for row in con.execute("SELECT series_id FROM series ORDER BY series_id").fetchall()]
        if not series:
            return []
    if isinstance(series, str):
        series = [series]
    series = list(series)
    if not series or any(not isinstance(item, str) or not item for item in series) or len(set(series)) != len(series):
        raise ValueError("Provide a non-empty list of distinct series identifiers")
    if due_only:
        recent = {
            series_id for series_id, frequency, status, finished in database.latest_syncs()
            if not _series_due(frequency, status, finished, today)
        }
        series = [series_id for series_id in series if series_id not in recent]
    results = []
    shared_responses = {}
    def request_shared(url):
        if url not in shared_responses:
            shared_responses[url] = _request(url)
        return shared_responses[url]
    for series_id in series:
        started = datetime.now(timezone.utc)
        provider = None
        try:
            info = metadata(series_id)
            provider = info["provider"]
            if provider not in PROVIDERS:
                raise ValueError("Unsupported provider")
            last = None if full else database.latest_data_date(series_id, info["kind"], today)
            start = last.isoformat() if last else None
            if provider in ("alpha_vantage", "stooq", "cboe", "ssga"):
                expected = {"alpha_vantage": "raw", "stooq": "unknown", "cboe": "not applicable", "ssga": "unadjusted NAV"}[provider]
                if info["kind"] != "market" or info["frequency"] != "D" or info["adjustment"] != expected:
                    raise ValueError("Market series definition does not match provider")
                if provider == "alpha_vantage":
                    data = alpha_vantage.fetch(info["provider_code"], full, _request)
                else:
                    data = PROVIDERS[provider](info["provider_code"], start, _request)
                if provider == "ssga" and data['definition'] != (info['metadata'] or {}).get('source_definition'):
                    raise ValueError('State Street fund definition changed; review before syncing')
                quality = validate.prices(data["prices"])
                if provider == "alpha_vantage" and start and data["prices"]:
                    earliest = min(row["session_date"] for row in data["prices"])
                    if earliest > start:
                        raise ValueError("Alpha Vantage compact history does not reach the last stored date; use full=True if your plan supports it")
                if provider == 'ssga':
                    quality.update(data['quality'])
                quality["adjustment"] = expected
                fetched = datetime.now(timezone.utc)
                rows = _window(data["prices"], "session_date", start, end)
                records = [{**row, "series_id": series_id, "fetched_at": fetched} for row in rows]
                log = dict(series_id=series_id, provider=provider, started_at=started, finished_at=fetched,
                           status="success", last_date=max((row["session_date"] for row in records), default=None), quality=quality)
                counts = database.write_price_sync(records, log)
                results.append({"series_id": series_id, "status": "success", **counts, "quality": quality})
                continue
            if info["kind"] != "macro":
                raise ValueError("Series is not supported by these macro providers")
            request = request_shared if provider in ("ny_fed", "treasury_yields", "ken_french", "cboe_put_call", "pink_sheet") else _request
            data = PROVIDERS[provider](info["provider_code"], start, request)
            if data["frequency"] != info["frequency"]:
                raise ValueError("Provider frequency or unit differs from registered definition")
            if provider in ("dbnomics", "world_bank", "eurostat", "fred_public"):
                if data["definition"] != (info["metadata"] or {}).get("source_definition") or (provider == "fred_public" and data["unit"] != info["unit"]):
                    raise ValueError(f"{provider} series definition changed; review before syncing")
            elif provider in ("eia", "insee"):
                if data["definition"] != (info["metadata"] or {}).get("source_definition") or data["unit"] != info["unit"]:
                    raise ValueError(f"{provider} series definition or unit changed; review before syncing")
            elif data["unit"] != info["unit"]:
                raise ValueError("Provider frequency or unit differs from registered definition")
            quality = validate.observations(data["observations"])
            rows = _window(data["observations"], "observation_date", start, end)
            if provider in ('cboe_put_call', 'cnn_mirror'):
                quality.update(data['quality'])
            if provider in ("dbnomics", "world_bank") and (info["metadata"] or {}).get("unit_verification") == "caller":
                quality["unit"] = "provided by caller; not independently verified"
            fetched = datetime.now(timezone.utc)
            records = [{**row, "series_id": series_id, "fetched_at": fetched} for row in rows]
            last_date = max((row["observation_date"] for row in records), default=None)
            log = dict(series_id=series_id, provider=provider, started_at=started, finished_at=fetched,
                       status="success", last_date=last_date, quality=quality)
            counts = database.write_sync(records, log)
            results.append({"series_id": series_id, "status": "success", **counts, "quality": quality})
        except Exception as exc:
            # Avoid persisting exception details which may contain provider URLs or secrets.
            error = str(exc) if isinstance(exc, (ValueError, KeyError, RuntimeError)) else f"{type(exc).__name__} during sync"
            for variable in ("FRED_API_KEY", "ALPHA_VANTAGE_API_KEY", "EIA_API_KEY"):
                key = os.environ.get(variable)
                if key:
                    error = error.replace(key, "[redacted]")
            log = dict(series_id=series_id, provider=provider, started_at=started,
                       finished_at=datetime.now(timezone.utc), status="error", error=error[:500])
            database.write_log(log)
            results.append({"series_id": series_id, "status": "error", "error": log["error"]})
    return results


def status():
    """Return synchronization history, most recent first."""
    with database.connect() as con:
        cursor = con.execute("SELECT * FROM sync_logs ORDER BY started_at DESC")
        return pd.DataFrame(cursor.fetchall(), columns=[column[0] for column in cursor.description])


def sync_vintage(series_id, as_of):
    """Save one full FRED end-of-day snapshot; no interpolation between snapshots."""
    from datetime import date
    try:
        day = date.fromisoformat(as_of)
    except (TypeError, ValueError):
        raise ValueError("as_of must be a YYYY-MM-DD date") from None
    if day >= datetime.now(timezone.utc).date():
        raise ValueError("Vintage date must be before the current UTC day")
    info = metadata(series_id)
    if info["provider"] != "fred" or info["kind"] != "macro":
        raise ValueError("Official vintage snapshots are supported only for FRED macro series")
    data = fred.fetch_vintage(info["provider_code"], as_of, _request)
    if data["frequency"] != info["frequency"] or data["unit"] != info["unit"]:
        raise ValueError("Vintage frequency or unit differs from registered definition")
    validate.observations(data["observations"])
    if any(date.fromisoformat(row["observation_date"]) > day for row in data["observations"]):
        raise ValueError("Vintage contains a future observation period")
    database.write_vintage(series_id, as_of, datetime.now(timezone.utc), data["observations"])
    return len(data["observations"])
