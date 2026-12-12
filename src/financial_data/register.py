"""Explicit series and catalog registration, separated from sync orchestration."""

import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
from urllib.parse import urlencode

from . import database, validate
from .api import search_catalog
from .providers import (
    amundi, aqr, betashares, boe, bundesbank, cboe, cftc_cot, cleveland_fed, cnn, damodaran, dbnomics, eia, euronext, eurostat, fred, goldprice, gpr, insee,
    japan_mof, ken_french, msci, ny_fed, pink_sheet, safe_rate, sec_edgar, shiller, ssga, stoxx, treasury_fiscal,
    treasury_yields, world_bank, yahoo,
)


def _request(url):
    import sys
    return sys.modules["financial_data.sync"]._request(url)


def _require_id(series_id):
    if not isinstance(series_id, str) or not series_id.strip():
        raise ValueError("A series identifier is required")


def register_series(series_id, name, provider, provider_code, frequency, unit, metadata=None):
    """Register an explicitly defined macro series before synchronization."""
    if provider not in ("fred", "ecb", "bis"):
        raise ValueError("Macro providers: fred, ecb, bis")
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, provider_code, frequency, unit)):
        raise ValueError("Series id, name, provider code, frequency and unit are required")
    database.write_series(dict(series_id=series_id, name=name, kind="macro", provider=provider,
                               provider_code=provider_code, frequency=frequency, unit=unit, metadata=metadata))


def _register_pink_sheet(item):
    database.write_series(dict(
        series_id=item.series_id, name=item["name"], kind="macro",
        provider="pink_sheet", provider_code=item.provider_code, frequency="M", unit=item.unit,
        metadata={"source_url": pink_sheet.PAGE, "category": item.category,
                  "period": "monthly average", "publication_time": "unknown"},
    ))


def _register_eurostat_catalog(item):
    definition = json.loads(item.source_definition)
    database.write_series(dict(
        series_id=item.series_id, name=item["name"], kind="macro",
        provider="eurostat", provider_code=item.provider_code, frequency=item.frequency, unit=item.unit,
        metadata={"source_definition": definition, "publication_time": "unknown"},
    ))


def _register_catalog_with_definition(item):
    definition = json.loads(item.source_definition)
    source = {"world_bank": "https://data.worldbank.org/", "eia": "https://www.eia.gov/"}[item.provider]
    details = {
        "source_definition": definition,
        "source_url": source,
        "catalog_category": item.category,
        "catalog_latest_observation": item.latest_observation,
        "publication_time": "unknown",
    }
    if item.provider == "world_bank":
        details["unit_verification"] = "caller" if not definition["source_unit"] else "source"
    database.write_series(dict(
        series_id=item.series_id, name=item["name"], kind="macro", provider=item.provider,
        provider_code=item.provider_code, frequency=item.frequency, unit=item.unit, metadata=details,
    ))


def _register_core_catalog(item):
    urls = {"ecb": "https://data.ecb.europa.eu/", "bis": "https://data.bis.org/", "fred": "https://fred.stlouisfed.org/"}
    details = {
        "catalog_category": item.category,
        "catalog_latest_observation": item.latest_observation,
        "source_url": urls[item.provider],
        "publication_time": "unknown",
    }
    if item.source_definition:
        details.update(json.loads(item.source_definition))
    register_series(item.series_id, item["name"], item.provider, item.provider_code,
                    item.frequency, item.unit, metadata=details)


def _register_safe_rate(item):
    if item.provider_code not in safe_rate.INDICES:
        raise ValueError("Unknown Safe Rate index")
    database.write_series(dict(
        series_id=item.series_id, name=item["name"], kind="macro", provider="safe_rate",
        provider_code=item.provider_code, frequency="D", unit="index points", currency="USD",
        value_kind="index level", adjustment="total return",
        metadata={"source_url": "https://saferate.com/treasury/indices",
                  "citation": "Safe Rate US Treasury Total Return Indices, Safe Rate, https://saferate.com/treasury/indices",
                  "methodology": "Safe Rate calculated from US Treasury prices; monthly rebalanced",
                  "publication_time": "unknown", "rights": "benchmarking permitted; index tracking license may be required"},
    ))


def _register_goldprice(item):
    database.write_series(dict(
        series_id=item.series_id, name=item["name"], kind="macro", provider="goldprice",
        provider_code=item.provider_code, frequency="D", unit="USD per troy ounce", currency="USD",
        value_kind="gold reference price", adjustment="not applicable",
        metadata={"source_url": "https://goldprice.com/gold-price-history",
                  "source_type": "third-party composite of historical LBMA fixes and Metals.dev closes",
                  "quality": "monthly comparison with World Bank shows discrepancies; not a tradable return",
                  "rights": "CC BY 4.0; attribution to GoldPrice.com required",
                  "publication_time": "unknown"},
    ))


def _register_amundi(item):
    isin, field, currency = amundi.parse_code(item.provider_code)
    database.write_series(dict(
        series_id=item.series_id, name=item["name"], kind="macro", provider="amundi",
        provider_code=item.provider_code, frequency="D", unit="index points", currency=currency if field == "adjusted_nav" else None,
        value_kind="adjusted fund NAV level" if field == "adjusted_nav" else "adjusted benchmark level",
        adjustment="source-adjusted; methodology not fully verified",
        metadata={"isin": isin, "source_url": "https://www.amundietf.fr/",
                  "field": amundi.FIELDS[field], "source": "Amundi product chart",
                  "quality": "not an exchange price; historical coverage and adjustment methodology limited",
                  "publication_time": "unknown"},
    ))


def _register_yahoo_catalog(item):
    details = json.loads(item.source_definition) if item.source_definition else {}
    mapping = details if details.get('mapping_source') == 'OpenFIGI ISIN and exchange; Yahoo search' else None
    register_yahoo_series(item.series_id, item.provider_code, _identity=mapping)


_CATALOG_REGISTRARS = {
    "amundi": _register_amundi,
    "stockquote": lambda item: register_sp500_total_return(item.series_id),
    "msci": lambda item: register_msci_index(item.series_id, item["name"], *item.provider_code.split("/")),
    "safe_rate": _register_safe_rate,
    "goldprice": _register_goldprice,
    "yahoo": _register_yahoo_catalog,
    "fred_public": lambda item: register_fred_public(item.series_id, item.provider_code),
    "ny_fed": lambda item: register_ny_fed_rate(item.series_id, item.provider_code),
    "betashares": lambda item: register_betashares_fund(item.series_id, item.provider_code),
    "cboe": lambda item: register_cboe_series(item.series_id, item.provider_code),
    "treasury_yields": lambda item: register_treasury_yield(item.series_id, item.provider_code),
    "ken_french": lambda item: register_french_series(item.series_id, item.provider_code),
    "ssga": lambda item: _register_ssga_nav(item.series_id, item.provider_code, json.loads(item.source_definition)),
    "cnn_mirror": lambda item: register_fear_greed(item.series_id),
    "cboe_put_call": lambda item: register_cboe_put_call(item.series_id, item.provider_code),
    "pink_sheet": _register_pink_sheet,
    "eurostat": _register_eurostat_catalog,
    "world_bank": _register_catalog_with_definition,
    "eia": _register_catalog_with_definition,
    "cftc_cot": lambda item: register_cftc_cot(item.series_id, item["name"], item.provider_code),
    "damodaran": lambda item: register_damodaran_series(item.series_id, item.provider_code),
    "cleveland_fed": lambda item: register_cleveland_fed_series(item.series_id, item.provider_code),
    "sec_edgar": lambda item: register_sec_edgar(item.series_id, *item.provider_code.split("/")[:1], item.provider_code.split("/")[2],
                                                 taxonomy=item.provider_code.split("/")[1], unit=item.provider_code.split("/")[3],
                                                 period=item.provider_code.split("/")[4], name=item["name"]),
    "bundesbank": lambda item: register_bundesbank_series(item.series_id, item["name"], item.provider_code),
    "boe": lambda item: register_boe_series(item.series_id, item.provider_code, name=item["name"]),
    "aqr": lambda item: register_aqr_factor(item.series_id, item.provider_code),
    "shiller": lambda item: register_shiller_series(item.series_id, item.provider_code),
    "gpr": lambda item: register_gpr_series(item.series_id, item.provider_code),
    "ny_fed_gscpi": lambda item: register_ny_fed_gscpi(item.series_id),
    "ny_fed_acm": lambda item: register_ny_fed_acm(item.series_id, item.provider_code),
    "japan_mof": lambda item: register_japan_jgb(item.series_id, item.provider_code),
    "stoxx": lambda item: register_stoxx_index(item.series_id, item.provider_code),
}


def register_catalog(series_id):
    """Select one bundled catalog series for subsequent synchronization."""
    if not isinstance(series_id, str) or not series_id:
        raise ValueError("A catalog series identifier is required")
    matches = search_catalog()
    matches = matches[matches["series_id"] == series_id]
    if len(matches) != 1:
        raise KeyError(f"Unknown catalog series: {series_id}")
    item = matches.iloc[0]
    if item.provider == "computed" and item.series_id == "EUR_OVERNIGHT_EONIA_ESTR":
        for source in ("ECB_EONIA_RATE", "ECB_ESTR_RATE", "ECB_EXR_D_USD_EUR_SP00_A"):
            try:
                from .api import metadata
                metadata(source)
            except KeyError:
                register_catalog(source)
        return
    handler = _CATALOG_REGISTRARS.get(item.provider, _register_core_catalog)
    handler(item)


def register_stoxx_index(series_id, provider_code):
    """Register a verified STOXX net total return or VSTOXX volatility index."""
    if not isinstance(series_id, str) or not series_id.strip() or provider_code not in stoxx.INDICES:
        raise ValueError("A series id and supported STOXX index are required")
    name, isin = stoxx.INDICES[provider_code]
    is_vol = provider_code == "v2tx"
    database.write_series(dict(
        series_id=series_id, name=name, kind="macro", provider="stoxx",
        provider_code=provider_code, frequency="D", unit="index points",
        currency=None if is_vol else "EUR",
        value_kind="implied volatility index" if is_vol else "index level",
        adjustment="not applicable" if is_vol else "net total return",
        metadata={"source_url": stoxx.VSTOXX_URL if is_vol else ("https://stoxx.com/index/" + provider_code + "/"),
                  "isin": isin, "publication_time": "unknown"},
    ))


def register_sp500_total_return(series_id="SP500_TOTAL_RETURN"):
    """Register the S&P 500 total-return index via the StockQuote mirror."""
    _require_id(series_id)
    database.write_series(dict(
        series_id=series_id, name="S&P 500 Total Return", kind="macro",
        provider="stockquote", provider_code="^SP500TR", frequency="D", unit="index points", currency="USD",
        value_kind="index level", adjustment="total return",
        metadata={"source_url": "https://www.stockquote.io/stocks/%5ESP500TR/history",
                  "source_type": "third-party mirror", "publication_time": "unknown"},
    ))


def register_msci_index(series_id, name, index_code, variant="NETR", currency="USD"):
    """Register an MSCI total-return index after validating its response."""
    if not all(isinstance(item, str) and item.strip() for item in (series_id, name, index_code, variant, currency)):
        raise ValueError("MSCI index metadata is required")
    code = "/".join((index_code, variant, currency))
    data = msci.fetch(code, None, _request)
    validate.observations(data["observations"])
    database.write_series(dict(
        series_id=series_id, name=name, kind="macro", provider="msci",
        provider_code=code, frequency="D", unit="index points", currency=currency,
        value_kind="index level", adjustment={"NETR": "net total return", "GRTR": "gross total return", "DHED": "net total return, 100% hedged to EUR"}[variant],
        metadata={"source_url": "https://www.msci.com/indexes", "publication_time": "unknown"},
    ))


def register_euronext_index(series_id, provider_code):
    """Register a verified Euronext gross or net total return index."""
    if not isinstance(series_id, str) or not series_id.strip() or provider_code not in euronext.INDICES:
        raise ValueError("A series id and supported Euronext total return index are required")
    name, adjustment = euronext.INDICES[provider_code]
    database.write_series(dict(
        series_id=series_id, name=name, kind="macro", provider="euronext",
        provider_code=provider_code, frequency="D", unit="index points", currency="EUR",
        value_kind="index level", adjustment=adjustment,
        metadata={"source_url": "https://live.euronext.com/en/product/indices/" + provider_code,
                  "history": "rolling two-year download", "publication_time": "unknown"},
    ))


def register_fred_public(series_id, provider_code):
    """Register a public FRED graph series using its current source metadata."""
    _require_id(series_id)
    data = fred.fetch_public(provider_code, None, _request)
    validate.observations(data["observations"])
    database.write_series(dict(
        series_id=series_id, name=data["definition"]["title"], kind="macro",
        provider="fred_public", provider_code=provider_code, frequency=data["frequency"], unit=data["unit"],
        metadata={"source_definition": data["definition"], "source_url": "https://fred.stlouisfed.org/series/" + provider_code,
                  "publication_time": "unknown", "vintages": "not available"},
    ))


def register_dbnomics_series(series_id, name, provider_code, unit):
    """Register one DBnomics series, capturing its source definition for future checks."""
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, provider_code, unit)):
        raise ValueError("Series id, name, provider code and verified unit are required")
    data = dbnomics.fetch(provider_code, None, _request)
    validate.observations(data["observations"])
    database.write_series(dict(
        series_id=series_id, name=name, kind="macro", provider="dbnomics",
        provider_code=provider_code, frequency=data["frequency"], unit=unit,
        metadata={"source_definition": data["definition"], "unit_verification": "caller"},
    ))


def register_eia_series(series_id, name, provider_code):
    """Register an EIA series after checking its source definition and unit."""
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, provider_code)):
        raise ValueError("Series id, name and provider code are required")
    data = eia.fetch(provider_code, None, _request)
    validate.observations(data["observations"])
    database.write_series(dict(
        series_id=series_id, name=name, kind="macro", provider="eia",
        provider_code=provider_code, frequency=data["frequency"], unit=data["unit"],
        metadata={"source_definition": data["definition"], "publication_time": "unknown"},
    ))


def register_insee_series(series_id, name, dataset, measure, dimensions):
    """Register an INSEE Melodi series with all non-time dimensions specified."""
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, dataset, measure)) or not isinstance(dimensions, dict):
        raise ValueError("Provide an identifier, dataset, measure and dimension mapping")
    code = dataset + "/" + measure + "?" + urlencode(sorted(dimensions.items()))
    data = insee.fetch(code, None, _request)
    validate.observations(data["observations"])
    database.write_series(dict(
        series_id=series_id, name=name, kind="macro", provider="insee",
        provider_code=code, frequency=data["frequency"], unit=data["unit"],
        metadata={"source_definition": data["definition"], "publication_time": "unknown"},
    ))


def register_world_bank_series(series_id, name, provider_code, unit):
    """Register a country/indicator with an explicit unit and checked definition."""
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, provider_code, unit)):
        raise ValueError("Series id, name, code and verified unit are required")
    data = world_bank.fetch(provider_code, None, _request)
    validate.observations(data["observations"])
    source_unit = data["definition"]["source_unit"]
    if source_unit and source_unit != unit:
        raise ValueError("World Bank unit differs from registered unit")
    database.write_series(dict(
        series_id=series_id, name=name, kind="macro", provider="world_bank",
        provider_code=provider_code, frequency="A", unit=unit,
        metadata={"source_definition": data["definition"], "unit_verification": "source" if source_unit else "caller"},
    ))


def register_treasury_debt_series(series_id, field):
    """Register a Debt to the Penny field in USD."""
    if not isinstance(series_id, str) or not series_id.strip() or field not in treasury_fiscal.FIELDS:
        raise ValueError("Provide an identifier and supported Treasury debt field")
    database.write_series(dict(
        series_id=series_id, name=f"US Treasury debt: {field}", kind="macro",
        provider="treasury_fiscal", provider_code=field, frequency="irregular", unit="USD", currency="USD",
        value_kind="debt outstanding", metadata={"source": "Debt to the Penny", "publication_time": "unknown"},
    ))


def register_treasury_yield(series_id, code):
    """Register a Treasury constant-maturity nominal or real par yield."""
    kind, sep, maturity = code.partition("/") if isinstance(code, str) else ("", "", "")
    choices = {"nominal": treasury_yields.NOMINAL, "real": treasury_yields.REAL}
    if not isinstance(series_id, str) or not series_id.strip() or not sep or maturity not in choices.get(kind, {}):
        raise ValueError("Unsupported Treasury yield curve or maturity")
    database.write_series(dict(
        series_id=series_id, name=f"US Treasury {kind} par yield {maturity}",
        kind="macro", provider="treasury_yields", provider_code=code, frequency="D", unit="percent per annum",
        currency="USD", value_kind="constant maturity par yield",
        metadata={"yield_type": kind, "publication_time": "unknown",
                  "source_url": "https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics"},
    ))


def register_french_series(series_id, code):
    """Register a source-reported daily factor or value-weight portfolio return."""
    if not isinstance(series_id, str) or not series_id.strip() or not isinstance(code, str):
        raise ValueError("Provide an identifier and French data series code")
    filename, sep, column = code.partition("/")
    if not sep or column not in ken_french.FILES.get(filename, ()):
        raise ValueError("Unsupported French data file or column")
    portfolio = "Portfolios" in filename
    kind = "portfolio daily total return" if portfolio else ("risk-free daily return" if column == "RF" else "long-short factor daily return")
    database.write_series(dict(
        series_id=series_id, name=f"Kenneth French {filename} - {column}", kind="macro",
        provider="ken_french", provider_code=code, frequency="D", unit="percent daily return", currency="USD",
        value_kind=kind, metadata={
            "source_url": "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html",
            "portfolio_weighting": "value-weighted" if portfolio else None, "publication_time": "unknown",
            "revision_history": "only corrections observed during collection", "research_data": True,
        },
    ))


def register_eurostat_series(series_id, name, dataset, dimensions):
    """Register one explicitly filtered Eurostat series and its source definition."""
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, dataset)):
        raise ValueError("Series id, name and dataset are required")
    if not isinstance(dimensions, dict) or not dimensions or any(not isinstance(k, str) or not isinstance(v, str) for k, v in dimensions.items()):
        raise ValueError("Eurostat dimensions must map names to single codes")
    code = dataset + "?" + urlencode(sorted(dimensions.items()))
    data = eurostat.fetch(code, None, _request)
    validate.observations(data["observations"])
    database.write_series(dict(
        series_id=series_id, name=name, kind="macro", provider="eurostat",
        provider_code=code, frequency=data["frequency"], unit=data["unit"],
        metadata={"source_definition": data["definition"], "publication_time": "unknown"},
    ))


def register_ny_fed_rate(series_id, rate):
    """Register an explicit NY Fed rate, percentile, volume or SOFR index field."""
    if not isinstance(series_id, str) or not series_id.strip() or not isinstance(rate, str):
        raise ValueError("Provide a series identifier and a supported field")
    _, field, unit, kind = ny_fed.definition(rate)
    if field == "percentRate":
        kind = "overnight reference rate"
    database.write_series(dict(
        series_id=series_id, name=f"New York Fed {rate}", kind="macro", provider="ny_fed",
        provider_code=rate, frequency="D", unit=unit, currency=None if field == "index" else "USD", value_kind=kind,
        metadata={"date_type": "effective_date", "publication_time": "unknown",
                  "source_url": "https://www.newyorkfed.org/markets/reference-rates",
                  "terms_url": "https://www.newyorkfed.org/privacy/termsofuse.html"},
    ))


def register_frankfurter_ecb_rate(series_id, quote):
    """Register one ECB EUR reference exchange rate via Frankfurter."""
    if not isinstance(series_id, str) or not series_id.strip() or not isinstance(quote, str) or not re.fullmatch(r"[A-Z]{3}", quote) or quote == "EUR":
        raise ValueError("Provide an identifier and a three-letter non-EUR quote currency")
    database.write_series(dict(
        series_id=series_id, name=f"ECB EUR/{quote} via Frankfurter", kind="macro",
        provider="frankfurter", provider_code=f"ECB/EUR/{quote}", frequency="D", unit=f"{quote} per EUR",
        currency=quote, value_kind="reference exchange rate",
        metadata={"source": "ECB", "intermediary": "Frankfurter", "base_currency": "EUR", "publication_time": "unknown",
                  "source_url": "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html"},
    ))


def register_price_series(series_id, name, provider_code, currency, metadata=None):
    """Register a raw daily Alpha Vantage equity series with caller-verified currency."""
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, provider_code, currency)):
        raise ValueError("Series id, name, symbol and currency are required")
    database.write_series(dict(
        series_id=series_id, name=name, kind="market", provider="alpha_vantage",
        provider_code=provider_code, frequency="D", unit=currency, currency=currency,
        value_kind="price", adjustment="raw", metadata=metadata,
    ))


def register_yahoo_series(series_id, ticker, *, adjustment=None, _identity=None):
    """Register a Yahoo Finance equity, ETF or index after checking its metadata."""
    _require_id(series_id)
    if not isinstance(ticker, str) or not ticker.strip():
        raise ValueError("A Yahoo Finance ticker is required")
    data = yahoo.fetch(ticker.strip(), None, _request)
    validate.prices(data["prices"], corporate_actions=data.get("corporate_actions"), strict_ohlc=False)
    definition = data["definition"]
    if _identity and (_identity.get('yahoo_symbol') != definition['symbol'] or not _identity.get('isin') or not _identity.get('figi')):
        raise ValueError('Yahoo ticker does not match the recorded identifier mapping')
    is_index = data["instrument_type"] == "INDEX"
    adj = adjustment or ("unknown" if is_index else "split-adjusted")
    value_kind = "index level" if is_index else "price"
    currency = data["currency"]
    database.write_series(dict(
        series_id=series_id, name=definition["name"], kind="market", provider="yahoo",
        provider_code=definition["symbol"], frequency="D", unit=currency or "index points",
        currency=currency, timezone=definition["timezone"], value_kind=value_kind, adjustment=adj,
        metadata={
            "source_definition": definition,
            "adjusted_close": "split and dividend adjusted" if not is_index else "same as close or index level",
            "corporate_actions": "dividends and splits stored in corporate_actions" if not is_index else "not applicable",
            "publication_time": "unknown",
            "quality": "Yahoo adjusted close requires independent financial validation; see research documentation",
            **({'isin': _identity['isin'], 'identifier_mapping': _identity} if _identity else {}),
        },
    ))


def _register_ssga_nav(series_id, ticker, definition):
    _require_id(series_id)
    database.write_series(dict(
        series_id=series_id, name=definition["fund_name"], kind="market",
        provider="ssga", provider_code=ticker, frequency="D", unit="USD", currency="USD",
        value_kind="fund NAV", adjustment="unadjusted NAV",
        metadata={"source_definition": definition, "close_field": "fund NAV, not exchange price",
                  "distribution_adjustment": "none", "split_adjustment": "none",
                  "source_url": "https://www.ssga.com/us/en/intermediary/etfs", "publication_time": "unknown"},
    ))


def register_ssga_nav(series_id, ticker):
    """Register an official State Street US ETF NAV after checking its workbook."""
    data = ssga.fetch(ticker, None, _request)
    validate.prices(data["prices"])
    _register_ssga_nav(series_id, ticker, data["definition"])


def register_stooq_series(series_id, name, provider_code, currency):
    """Register a Stooq instrument with an explicitly unspecified adjustment."""
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, provider_code, currency)):
        raise ValueError("Series id, name, Stooq symbol and currency are required")
    database.write_series(dict(
        series_id=series_id, name=name, kind="market", provider="stooq",
        provider_code=provider_code, frequency="D", unit=currency, currency=currency,
        value_kind="price", adjustment="unknown", metadata={"currency_verification": "caller"},
    ))


def register_betashares_fund(series_id, ticker):
    """Register an issuer-published fund total-return level, not a market price."""
    _require_id(series_id)
    if ticker not in betashares.FUNDS:
        raise ValueError('Unsupported Betashares fund')
    name, hedged = betashares.FUNDS[ticker]
    details = {
        'GGUS': {'management': 'active', 'leverage': 'variable, internally geared; not a fixed daily multiple'},
        'OOO': {'exposure': 'synthetic exposure to crude oil futures'},
        'QAU': {'exposure': 'physical gold bullion'},
    }.get(ticker, {})
    database.write_series(dict(
        series_id=series_id, name='Betashares ' + name, kind='macro', provider='betashares',
        provider_code=ticker, frequency='D', unit='index points', currency='AUD',
        value_kind='fund NAV total return index', adjustment='distributions reinvested',
        metadata={
            'source_url': 'https://www.betashares.com.au/wp-admin/admin-ajax.php?action=fund_nav_csv&ticker=' + ticker,
            'source': 'Betashares', 'ticker': ticker, 'listing': 'ASX',
            'currency_hedged_to_aud': hedged,
            'method': 'issuer total fund return based on NAV after management costs with distributions reinvested',
            'limitations': 'not an exchange price; excludes brokerage, bid-ask spread and investor taxes',
            'publication_time': 'unknown',
            **details,
        },
    ))


def register_cboe_series(series_id, provider_code):
    """Register a supported Cboe volatility or strategy index."""
    if not isinstance(series_id, str) or not series_id.strip() or provider_code not in cboe._COLUMNS:
        raise ValueError("Provide an identifier and a supported Cboe index")
    if provider_code in cboe.STRATEGY_INDICES:
        name, launch = cboe.STRATEGY_INDICES[provider_code]
        database.write_series(dict(
            series_id=series_id, name=name, kind="market", provider="cboe",
            provider_code=provider_code, frequency="D", unit="index points", currency="USD",
            value_kind="strategy index level", adjustment="total return",
            metadata={"source_url": f"https://www.cboe.com/us/indices/dashboard/{provider_code}/",
                      "launch_date": launch, "pre_launch_history": "back-tested",
                      "investability": "hypothetical benchmark, not a traded fund; costs may differ",
                      "publication_time": "unknown"},
        ))
        return
    database.write_series(dict(
        series_id=series_id, name=f"Cboe {provider_code}", kind="market", provider="cboe",
        provider_code=provider_code, frequency="D", unit="index points", value_kind="implied volatility index",
        adjustment="not applicable", metadata={"fields": "daily closing level", "publication_time": "unknown"},
    ))


def register_fear_greed(series_id="CNN_FEAR_GREED"):
    """Register the CNN score distributed by a third-party historical mirror."""
    _require_id(series_id)
    database.write_series(dict(
        series_id=series_id, name="CNN Fear & Greed Index (third-party mirror)",
        kind="macro", provider="cnn_mirror", provider_code="fear_and_greed", frequency="D",
        unit="index points (0-100)", value_kind="market sentiment score",
        metadata={
            "source_url": cnn.URL, "original_source": "CNN",
            "history": "before 2021-02-01: third-party compiled archive; later: third-party CNN mirror",
            "publication_time": "unknown", "vintage_history": "not available",
        },
    ))


def register_cboe_put_call(series_id, code):
    """Register a Cboe volume put/call ratio; SPX historical definition differs from modern SPX aggregate."""
    if not isinstance(series_id, str) or not series_id.strip() or code not in cboe._PC_FILES:
        raise ValueError("Provide a series identifier and supported Cboe ratio")
    database.write_series(dict(
        series_id=series_id, name=f"Cboe {code} put/call volume ratio",
        kind="macro", provider="cboe_put_call", provider_code=code, frequency="D",
        unit="put volume / call volume", value_kind="options volume put/call ratio",
        metadata={
            "source_url": "https://www.cboe.com/us/options/market_statistics/historical_data/",
            "coverage": "archives to 2019-10-04; later dates only when collected or explicitly backfilled",
            "publication_time": "unknown", "note": "Cboe scope and product definitions may change over time",
        },
    ))


def register_cftc_cot(series_id, name, provider_code):
    """Register one weekly CFTC Commitments of Traders positioning series."""
    _require_id(series_id)
    if not isinstance(name, str) or not name.strip():
        raise ValueError("A series name is required")
    dataset, contract, field, unit, value_kind, _ = cftc_cot.parse_code(provider_code)
    database.write_series(dict(
        series_id=series_id, name=name.strip(), kind="macro",
        provider="cftc_cot", provider_code=provider_code, frequency="W",
        unit=unit, value_kind=value_kind,
        metadata={
            "dataset": dataset,
            "cftc_contract_market_code": contract,
            "field": field,
            "date_type": "tuesday_positioning_date",
            "publication_time": "unknown (typically released Friday 15:30 ET; not point-in-time)",
            "source_url": f"{cftc_cot.BASE}{cftc_cot.DATASETS[dataset]}.json",
        },
    ))


def register_damodaran_series(series_id, code):
    """Register one annual Aswath Damodaran (NYU Stern) US valuation / implied ERP series."""
    _require_id(series_id)
    if not isinstance(code, str) or code not in damodaran.SERIES:
        raise ValueError("Unsupported Damodaran series code")
    column_name, unit, value_kind = damodaran.SERIES[code]
    database.write_series(dict(
        series_id=series_id, name=f"Damodaran US S&P 500 — {column_name}", kind="macro",
        provider="damodaran", provider_code=code, frequency="A",
        unit=unit, currency="USD" if "USD" in unit else None, value_kind=value_kind,
        metadata={
            "source_url": damodaran.URL,
            "source": "Aswath Damodaran (NYU Stern)",
            "source_column": column_name,
            "publication_time": "unknown (annual update; not point-in-time)",
        },
    ))


def register_cleveland_fed_series(series_id, code):
    """Register one monthly Cleveland Fed model inflation expectation or real rate series."""
    _require_id(series_id)
    if not isinstance(code, str) or code not in cleveland_fed.SERIES:
        raise ValueError("Unsupported Cleveland Fed series code")
    sheet_name, column_name, unit, value_kind = cleveland_fed.SERIES[code]
    database.write_series(dict(
        series_id=series_id, name=f"Cleveland Fed — {column_name}", kind="macro",
        provider="cleveland_fed", provider_code=code, frequency="M",
        unit=unit, value_kind=value_kind,
        metadata={
            "source_url": cleveland_fed.URL,
            "source": "Federal Reserve Bank of Cleveland",
            "sheet": sheet_name,
            "source_column": column_name,
            "publication_time": "unknown (model estimate; may be re-estimated; not point-in-time)",
        },
    ))


def register_sec_edgar(series_id, ticker_or_cik, concept, *, taxonomy="us-gaap", unit="USD", period="annual", name=None):
    """Register one SEC EDGAR XBRL company concept series after validating its live payload."""
    _require_id(series_id)
    if not isinstance(ticker_or_cik, str) or not ticker_or_cik.strip():
        raise ValueError("A US ticker or 10-digit SEC CIK is required")
    raw_id = ticker_or_cik.strip()
    if re.fullmatch(r"\d{1,10}", raw_id):
        cik = raw_id.zfill(10)
        entity_title = None
    else:
        cik, entity_title = sec_edgar.lookup_cik(raw_id, _request)
    code = f"{cik}/{taxonomy}/{concept}/{unit}/{period}"
    _, _, _, _, _, frequency = sec_edgar.parse_code(code)
    data = sec_edgar.fetch(code, None, _request)
    validate.observations(data["observations"])
    entity = data.get("entity_name") or entity_title or f"CIK {cik}"
    label = data.get("label") or concept
    series_name = name.strip() if isinstance(name, str) and name.strip() else f"{entity} — {label} ({period})"
    currency = "USD" if unit == "USD" else None
    database.write_series(dict(
        series_id=series_id, name=series_name, kind="macro",
        provider="sec_edgar", provider_code=code, frequency=frequency,
        unit=unit, currency=currency, value_kind=f"SEC XBRL {data['fact_kind']} ({period})",
        metadata={
            "cik": cik,
            "entity_name": entity,
            "taxonomy": taxonomy,
            "concept": concept,
            "period": period,
            "fact_kind": data["fact_kind"],
            "vintage_date_meaning": "SEC filing date (filed); intraday timestamp not assumed",
            "source_url": f"{sec_edgar.CONCEPT_BASE}CIK{cik}/{taxonomy}/{concept}.json",
        },
    ))


def register_bundesbank_series(series_id, name, provider_code, *, currency="EUR", value_kind="sovereign yield"):
    """Register one Deutsche Bundesbank SDMX series after validating its live definition."""
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, provider_code)):
        raise ValueError("Series id, name and Bundesbank code are required")
    data = bundesbank.fetch(provider_code, None, _request)
    validate.observations(data["observations"])
    flow, _, key = provider_code.partition("/")
    database.write_series(dict(
        series_id=series_id, name=name.strip(), kind="macro", provider="bundesbank",
        provider_code=provider_code, frequency=data["frequency"], unit=data["unit"],
        currency=currency, value_kind=value_kind,
        metadata={
            "source_definition": data["definition"],
            "source": "Deutsche Bundesbank",
            "source_url": f"https://api.statistiken.bundesbank.de/rest/data/{flow}/{key}",
            "publication_time": "unknown",
        },
    ))


def register_boe_series(series_id, code, *, name=None):
    """Register one Bank of England IADB daily policy rate or Gilt yield series."""
    _require_id(series_id)
    if not isinstance(code, str) or code not in boe.SERIES:
        raise ValueError("Unsupported Bank of England series code")
    default_name, unit, value_kind = boe.SERIES[code]
    database.write_series(dict(
        series_id=series_id, name=(name.strip() if isinstance(name, str) and name.strip() else default_name),
        kind="macro", provider="boe", provider_code=code, frequency="D",
        unit=unit, currency="GBP", value_kind=value_kind,
        metadata={
            "source": "Bank of England IADB",
            "source_url": "https://www.bankofengland.co.uk/boeapps/database/",
            "publication_time": "unknown",
        },
    ))


def register_aqr_factor(series_id, code):
    """Register one monthly AQR Data Library academic factor return series (QMJ or BAB)."""
    _require_id(series_id)
    dataset, region = aqr.parse_code(code)
    url, sheet_name, label = aqr.DATASETS[dataset]
    database.write_series(dict(
        series_id=series_id, name=f"AQR {label} — {region}", kind="macro",
        provider="aqr", provider_code=code, frequency="M",
        unit="ratio (decimal)", currency="USD", value_kind="long-short factor monthly return",
        metadata={
            "source": "AQR Capital Management, LLC",
            "citation": "AQR Capital Management, LLC",
            "source_url": url,
            "sheet": sheet_name,
            "research_data": True,
            "note": "hypothetical academic research factor portfolio; not a live fund return",
            "publication_time": "unknown",
        },
    ))


def register_shiller_series(series_id, code):
    """Register one monthly Robert Shiller long-term US market/CAPE series (since 1871)."""
    _require_id(series_id)
    if not isinstance(code, str) or code not in shiller.SERIES:
        raise ValueError("Unsupported Shiller series code")
    _, label, unit, value_kind = shiller.SERIES[code]
    database.write_series(dict(
        series_id=series_id, name=label, kind="macro", provider="shiller",
        provider_code=code, frequency="M", unit=unit, currency="USD" if "index points" in unit else None,
        value_kind=value_kind,
        metadata={
            "source": "Robert J. Shiller (Yale / shillerdata.com)",
            "source_url": shiller.PAGE,
            "publication_time": "unknown (monthly update; recent months may use provisional estimates)",
        },
    ))


def register_gpr_series(series_id, code):
    """Register one Caldara & Iacoviello Geopolitical Risk Index series (monthly or daily)."""
    _require_id(series_id)
    if not isinstance(code, str) or code not in gpr.SERIES:
        raise ValueError("Unsupported GPR series code")
    url, frequency, column, label = gpr.SERIES[code]
    database.write_series(dict(
        series_id=series_id, name=label, kind="macro", provider="gpr",
        provider_code=code, frequency=frequency, unit="index (1985-2019=100)",
        value_kind="geopolitical risk index",
        metadata={
            "source": "Dario Caldara & Matteo Iacoviello (Federal Reserve Board)",
            "source_url": url,
            "source_column": column,
            "publication_time": "unknown",
        },
    ))


def register_ny_fed_gscpi(series_id="NYFED_GSCPI"):
    """Register the monthly New York Fed Global Supply Chain Pressure Index (GSCPI)."""
    _require_id(series_id)
    database.write_series(dict(
        series_id=series_id, name="New York Fed Global Supply Chain Pressure Index (GSCPI)",
        kind="macro", provider="ny_fed_gscpi", provider_code="GSCPI", frequency="M",
        unit="standard deviations from average", value_kind="supply chain pressure index",
        metadata={
            "source": "Federal Reserve Bank of New York",
            "source_url": ny_fed.GSCPI_URL,
            "publication_time": "unknown (monthly release; historical revisions possible)",
        },
    ))


def register_ny_fed_acm(series_id, code):
    """Register one daily NY Fed ACM Treasury term premium or fitted yield series (since 1961)."""
    _require_id(series_id)
    if not isinstance(code, str) or code not in ny_fed.ACM_SERIES:
        raise ValueError("Unsupported NY Fed ACM series code")
    database.write_series(dict(
        series_id=series_id, name=ny_fed.ACM_SERIES[code], kind="macro",
        provider="ny_fed_acm", provider_code=code, frequency="D",
        unit="percent per annum", currency="USD",
        value_kind="treasury term premium" if code.startswith("ACMTP") else "fitted treasury yield",
        metadata={
            "source": "Federal Reserve Bank of New York (Adrian-Crump-Moench)",
            "source_url": ny_fed.ACM_URL,
            "publication_time": "unknown (model estimate; may be re-estimated)",
        },
    ))


def register_japan_jgb(series_id, maturity):
    """Register one daily Japan Ministry of Finance JGB constant-maturity yield series."""
    _require_id(series_id)
    if not isinstance(maturity, str) or maturity not in japan_mof.MATURITIES:
        raise ValueError("Unsupported Japan MoF JGB maturity")
    database.write_series(dict(
        series_id=series_id, name=f"Japan Government Bond {maturity} Yield (MoF, daily)",
        kind="macro", provider="japan_mof", provider_code=maturity, frequency="D",
        unit="percent per annum", currency="JPY", value_kind="sovereign constant-maturity yield",
        metadata={
            "source": "Ministry of Finance Japan",
            "source_url": japan_mof.CURRENT_URL,
            "publication_time": "unknown",
        },
    ))


def register_manual_series(
    series_id,
    name,
    *,
    frequency="D",
    unit="index points",
    currency=None,
    value_kind="manual series",
    adjustment=None,
    provider_code=None,
    metadata=None,
):
    """Register a manually maintained local series (skipped by automatic remote sync)."""
    _require_id(series_id)
    if not all(isinstance(x, str) and x.strip() for x in (name, frequency, unit)):
        raise ValueError("Name, frequency and unit are required")
    details = {"maintenance": "manual import only; excluded from automatic remote sync", "publication_time": "unknown"}
    if metadata:
        details.update(metadata)
    database.write_series(dict(
        series_id=series_id, name=name.strip(), kind="macro",
        provider="manual", provider_code=(provider_code or series_id).strip(),
        frequency=frequency.strip(), unit=unit.strip(), currency=currency,
        value_kind=value_kind, adjustment=adjustment, metadata=details,
    ))


def import_manual_csv(series_id, csv_path, *, date_col="Date", value_col="VL"):
    """Load or update observations for a registered manual series from a local CSV file."""
    from .api import metadata as read_metadata

    info = read_metadata(series_id)
    if info["provider"] != "manual" or info["kind"] != "macro":
        raise ValueError("import_manual_csv requires a registered manual macro series")
    path = Path(csv_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"CSV file not found: {path}")

    started = datetime.now(timezone.utc)
    rows = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not {date_col, value_col}.issubset(reader.fieldnames):
            raise ValueError(f"CSV must contain columns {date_col!r} and {value_col!r}")
        for item in reader:
            raw_date = (item.get(date_col) or "").strip()
            if not raw_date:
                continue
            raw_val = (item.get(value_col) or "").strip()
            if raw_val == "":
                val = None
            else:
                val = float(raw_val)
                if not math.isfinite(val):
                    raise ValueError(f"Non-finite value on {raw_date}")
            rows.append({"observation_date": raw_date[:10], "value": val, "status": "manual"})

    if not rows:
        raise ValueError("CSV contains no observations")
    quality = validate.observations(rows)
    quality["source_file"] = path.name
    fetched = datetime.now(timezone.utc)
    records = [{**row, "series_id": series_id, "fetched_at": fetched} for row in rows]
    log = dict(
        series_id=series_id, provider="manual", started_at=started, finished_at=fetched,
        status="success", last_date=max(row["observation_date"] for row in rows), quality=quality,
    )
    with database.sync_lock():
        counts = database.write_sync(records, log)
    return {"series_id": series_id, "status": "success", **counts, "quality": quality}
