"""Explicit per-series synchronization with bounded retries and transactional writes."""

from datetime import datetime, timedelta, timezone
import time
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pandas as pd

from . import database, validate
from .api import metadata
from .providers import alpha_vantage, cboe, dbnomics, ecb, fred, stooq

PROVIDERS = {"fred": fred.fetch, "ecb": ecb.fetch, "alpha_vantage": alpha_vantage.fetch, "dbnomics": dbnomics.fetch, "stooq": stooq.fetch, "cboe": cboe.fetch}
_last_request = 0.0


def _request(url):
    global _last_request
    for attempt in range(3):
        try:
            time.sleep(max(0, 0.55 - (time.monotonic() - _last_request)))
            _last_request = time.monotonic()
            with urlopen(Request(url, headers={"User-Agent": "financial-data-engine/0.0.1"}), timeout=30) as response:
                return response.read()
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise RuntimeError(f"Provider HTTP error {exc.code}") from None
            delay = exc.headers.get("Retry-After", "")
            if delay.isdigit() and int(delay) > 60:
                raise RuntimeError("Provider requested a retry after more than 60 seconds") from None
            delay = int(delay) if delay.isdigit() else 2 ** attempt
        except (URLError, TimeoutError, OSError):
            if attempt == 2:
                raise RuntimeError("Provider connection failed") from None
            delay = 2 ** attempt
        time.sleep(delay)


def register_series(series_id, name, provider, provider_code, frequency, unit, metadata=None):
    """Register an explicitly defined macro series before synchronization."""
    if provider not in ("fred", "ecb"):
        raise ValueError("Macro providers: fred, ecb")
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, provider_code, frequency, unit)):
        raise ValueError("Series id, name, provider code, frequency and unit are required")
    database.write_series(dict(series_id=series_id, name=name, kind="macro", provider=provider,
                               provider_code=provider_code, frequency=frequency, unit=unit, metadata=metadata))




def register_dbnomics_series(series_id, name, provider_code, unit):
    """Register one DBnomics series, capturing its source definition for future checks."""
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, provider_code, unit)):
        raise ValueError("Series id, name, provider code and verified unit are required")
    data = dbnomics.fetch(provider_code, None, _request)
    validate.observations(data["observations"])
    database.write_series(dict(series_id=series_id, name=name, kind="macro", provider="dbnomics",
        provider_code=provider_code, frequency=data["frequency"], unit=unit,
        metadata={"source_definition": data["definition"], "unit_verification": "caller"}))


def register_price_series(series_id, name, provider_code, currency, metadata=None):
    """Register a raw daily Alpha Vantage equity series with caller-verified currency."""
    if not all(isinstance(x, str) and x.strip() for x in (series_id, name, provider_code, currency)):
        raise ValueError("Series id, name, symbol and currency are required")
    database.write_series(dict(series_id=series_id, name=name, kind="market", provider="alpha_vantage",
        provider_code=provider_code, frequency="D", unit=currency, currency=currency,
        value_kind="price", adjustment="raw", metadata=metadata))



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

def sync(series, full=False):
    """Sync each registered series independently; return one result per series."""
    if isinstance(series, str):
        series = [series]
    series = list(series)
    if not series or any(not isinstance(item, str) or not item for item in series) or len(set(series)) != len(series):
        raise ValueError("Provide a non-empty list of distinct series identifiers")
    results = []
    for series_id in series:
        started = datetime.now(timezone.utc)
        provider = None
        try:
            info = metadata(series_id)
            provider = info["provider"]
            if provider not in PROVIDERS:
                raise ValueError("Unsupported provider")
            if provider in ("alpha_vantage", "stooq", "cboe"):
                expected = {"alpha_vantage": "raw", "stooq": "unknown", "cboe": "not applicable"}[provider]
                if info["kind"] != "market" or info["frequency"] != "D" or info["adjustment"] != expected:
                    raise ValueError("Market series definition does not match provider")
                if provider == "alpha_vantage":
                    data = alpha_vantage.fetch(info["provider_code"], full, _request)
                else:
                    with database.connect() as con:
                        last = con.execute("SELECT max(session_date) FROM prices WHERE series_id = ?", [series_id]).fetchone()[0]
                    start = (last - timedelta(days=90)).isoformat() if last and not full else None
                    data = PROVIDERS[provider](info["provider_code"], start, _request)
                quality = validate.prices(data["prices"])
                quality["adjustment"] = expected
                fetched = datetime.now(timezone.utc)
                records = [{**row, "series_id": series_id, "fetched_at": fetched} for row in data["prices"]]
                log = dict(series_id=series_id, provider=provider, started_at=started, finished_at=fetched,
                           status="success", last_date=max((row["session_date"] for row in records), default=None), quality=quality)
                counts = database.write_price_sync(records, log)
                results.append({"series_id": series_id, "status": "success", **counts, "quality": quality})
                continue
            if info["kind"] != "macro":
                raise ValueError("Series is not supported by these macro providers")
            with database.connect() as con:
                last = con.execute("SELECT max(observation_date) FROM observations WHERE series_id = ?", [series_id]).fetchone()[0]
            # A bounded overlap catches recent revisions; full=True checks older history.
            start = (last - timedelta(days=90)).isoformat() if last and not full else None
            data = PROVIDERS[provider](info["provider_code"], start, _request)
            if data["frequency"] != info["frequency"]:
                raise ValueError("Provider frequency or unit differs from registered definition")
            if provider == "dbnomics":
                if data["definition"] != (info["metadata"] or {}).get("source_definition"):
                    raise ValueError("DBnomics series definition changed; review before syncing")
            elif data["unit"] != info["unit"]:
                raise ValueError("Provider frequency or unit differs from registered definition")
            quality = validate.observations(data["observations"])
            if provider == "dbnomics":
                quality["unit"] = "provided by caller; not independently verified"
            fetched = datetime.now(timezone.utc)
            records = [{**row, "series_id": series_id, "fetched_at": fetched} for row in data["observations"]]
            last_date = max((row["observation_date"] for row in records), default=None)
            log = dict(series_id=series_id, provider=provider, started_at=started, finished_at=fetched,
                       status="success", last_date=last_date, quality=quality)
            counts = database.write_sync(records, log)
            results.append({"series_id": series_id, "status": "success", **counts, "quality": quality})
        except Exception as exc:
            # Avoid persisting exception details which may contain provider URLs or secrets.
            error = str(exc) if isinstance(exc, (ValueError, KeyError, RuntimeError)) else f"{type(exc).__name__} during sync"
            for variable in ("FRED_API_KEY", "ALPHA_VANTAGE_API_KEY"):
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
