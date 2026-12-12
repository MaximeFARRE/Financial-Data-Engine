"""Explicit per-series synchronization with bounded retries and transactional writes."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
import os
import re
import threading
import time
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import duckdb
import pandas as pd
import requests

from . import database, register as _register, validate
from .api import metadata, search_catalog
from .providers import (
    alpha_vantage, amundi, aqr, betashares, bis, boe, bundesbank, cboe, cftc_cot, cleveland_fed, cnn, damodaran, dbnomics, ecb, eia, euronext, eurostat,
    frankfurter, fred, goldprice, gpr, insee, japan_mof, ken_french, msci, ny_fed, openfigi, pink_sheet,
    safe_rate, sec_edgar, shiller, ssga, stockquote, stooq, stoxx, treasury_fiscal, treasury_yields, world_bank,
    yahoo,
)

_DEFAULT_AV_FETCH = alpha_vantage.fetch

PROVIDERS = {
    "amundi": amundi.fetch,
    "fred": fred.fetch,
    "fred_public": fred.fetch_public,
    "ecb": ecb.fetch,
    "bis": bis.fetch,
    "eia": eia.fetch,
    "insee": insee.fetch,
    "ken_french": ken_french.fetch,
    "betashares": betashares.fetch,
    "alpha_vantage": _DEFAULT_AV_FETCH,
    "dbnomics": dbnomics.fetch,
    "stooq": stooq.fetch,
    "ssga": ssga.fetch,
    "cboe": cboe.fetch,
    "cboe_put_call": cboe.fetch_put_call,
    "cnn_mirror": cnn.fetch,
    "world_bank": world_bank.fetch,
    "treasury_fiscal": treasury_fiscal.fetch,
    "treasury_yields": treasury_yields.fetch,
    "eurostat": eurostat.fetch,
    "ny_fed": ny_fed.fetch,
    "frankfurter": frankfurter.fetch,
    "pink_sheet": pink_sheet.fetch,
    "euronext": euronext.fetch,
    "msci": msci.fetch,
    "stockquote": stockquote.fetch,
    "stoxx": stoxx.fetch,
    "safe_rate": safe_rate.fetch,
    "goldprice": goldprice.fetch,
    "yahoo": yahoo.fetch,
    "cftc_cot": cftc_cot.fetch,
    "damodaran": damodaran.fetch,
    "cleveland_fed": cleveland_fed.fetch,
    "sec_edgar": sec_edgar.fetch,
    "bundesbank": bundesbank.fetch,
    "boe": boe.fetch,
    "aqr": aqr.fetch,
    "shiller": shiller.fetch,
    "gpr": gpr.fetch,
    "ny_fed_gscpi": ny_fed.fetch_gscpi,
    "ny_fed_acm": ny_fed.fetch_acm,
    "japan_mof": japan_mof.fetch,
}

_MARKET_RULES = {
    "alpha_vantage": {"adjustment": "raw", "pass_full": True},
    "stooq": {"adjustment": "unknown"},
    "cboe": {"adjustment": "not applicable"},
    "ssga": {"adjustment": "unadjusted NAV", "check_definition": True},
    "yahoo": {"has_actions": True, "strict_ohlc": False},
}

_MACRO_RULES = {
    "ny_fed": {"shared_http": True},
    "safe_rate": {"shared_http": True},
    "treasury_yields": {"shared_http": True},
    "ken_french": {"shared_http": True},
    "cboe_put_call": {"shared_http": True, "merge_quality": True},
    "pink_sheet": {"shared_http": True},
    "cftc_cot": {"shared_http": True},
    "damodaran": {"shared_http": True},
    "cleveland_fed": {"shared_http": True},
    "sec_edgar": {"shared_http": True},
    "aqr": {"shared_http": True},
    "shiller": {"shared_http": True},
    "gpr": {"shared_http": True},
    "ny_fed_acm": {"shared_http": True},
    "japan_mof": {"shared_http": True},
    "bundesbank": {"check_definition": True, "check_unit": True},
    "cnn_mirror": {"merge_quality": True},
    "amundi": {"merge_quality": True},
    "dbnomics": {"check_definition": True, "check_unit": False, "caller_unit": True},
    "world_bank": {"shared_http": True, "check_definition": True, "check_unit": False, "caller_unit": True},
    "eurostat": {"check_definition": True, "check_unit": False},
    "fred_public": {"check_definition": True, "check_unit": True},
    "eia": {"check_definition": True, "check_unit": True},
    "insee": {"check_definition": True, "check_unit": True},
}

_last_request = 0.0
_throttle_guard = threading.Lock()
_host_locks = {}
_last_request_by_host = {}
_thread_local = threading.local()
_ORIG_REQUESTS_GET = requests.get
_ORIG_REQUESTS_POST = requests.post
_RETRY_STATUS_CODES = (429, 500, 502, 503, 504)


def _http_session():
    session = getattr(_thread_local, "session", None)
    if session is None:
        session = requests.Session()
        _thread_local.session = session
    return session


def _throttle(url, interval):
    host = urlparse(url).netloc
    with _throttle_guard:
        lock = _host_locks.setdefault(host, threading.Lock())
    with lock:
        last = _last_request_by_host.get(host, _last_request)
        time.sleep(max(0, interval - (time.monotonic() - last)))
        _last_request_by_host[host] = time.monotonic()


def _sync_workers():
    configured = os.environ.get("FINANCIAL_DATA_SYNC_WORKERS", "6")
    try:
        workers = int(configured)
    except ValueError:
        raise ValueError("FINANCIAL_DATA_SYNC_WORKERS must be an integer between 1 and 12") from None
    if not 1 <= workers <= 12:
        raise ValueError("FINANCIAL_DATA_SYNC_WORKERS must be an integer between 1 and 12")
    return workers


def _request(url, *, payload=None):
    configured = os.environ.get("FINANCIAL_DATA_REQUEST_INTERVAL", "0.55")
    try:
        interval = float(configured)
    except ValueError:
        raise ValueError("FINANCIAL_DATA_REQUEST_INTERVAL must be a number of seconds") from None
    if not 0.55 <= interval <= 60:
        raise ValueError("FINANCIAL_DATA_REQUEST_INTERVAL must be between 0.55 and 60 seconds")
    for attempt in range(4):
        effective_interval = max(interval, 2.1) if url.startswith("https://api.insee.fr/") else interval
        _throttle(url, effective_interval)
        try:
            agent = (
                os.environ.get("SEC_EDGAR_USER_AGENT", "FinancialDataEngine/0.1.0 (contact@financial-data-engine.local)")
                if url.startswith(("https://data.sec.gov/", "https://www.sec.gov/"))
                else "Mozilla/5.0" if url.startswith(("https://saferate.com/", "https://goldprice.com/", "https://shillerdata.com/"))
                else requests.utils.default_user_agent() if url.startswith("https://fred.stlouisfed.org/")
                else "financial-data-engine/0.1.0"
            )
            if payload is None:
                getter = _http_session().get if requests.get is _ORIG_REQUESTS_GET else requests.get
                response = getter(url, headers={"User-Agent": agent}, timeout=30)
            else:
                poster = _http_session().post if requests.post is _ORIG_REQUESTS_POST else requests.post
                response = poster(url, json=payload, headers={"User-Agent": agent}, timeout=30)
        except requests.RequestException:
            if attempt == 3:
                raise RuntimeError("Provider connection failed") from None
            time.sleep(2 ** (attempt + 1))
            continue
        if 200 <= response.status_code < 300:
            return response.content
        if response.status_code not in _RETRY_STATUS_CODES or attempt == 3:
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
        time.sleep(int(delay) if delay.isdigit() else 2 ** (attempt + 1))


def ensure(identifier, *, provider=None, full=False):
    """Find or register one unambiguous series, sync it and describe stored data."""
    if not isinstance(identifier, str) or not identifier.strip():
        raise ValueError("An instrument or series identifier is required")
    if provider is not None and (not isinstance(provider, str) or provider not in (*PROVIDERS, "computed")):
        raise ValueError("Unsupported provider")
    if not isinstance(full, bool):
        raise ValueError("full must be a boolean")
    identifier = identifier.strip()
    if identifier == "EUR_OVERNIGHT_EONIA_ESTR":
        if provider not in (None, "computed"):
            raise ValueError("The series does not belong to the requested provider")
        from .api import eur_overnight_index
        sync_result = sync(identifier, full=full)[0]
        if sync_result["status"] != "success":
            raise RuntimeError(f"Synchronization failed for {identifier}: {sync_result.get('error', 'unknown error')}")
        levels = eur_overnight_index()
        return {"series_id": identifier, "provider": "computed", "provider_code": identifier,
                "kind": "macro", "value_kind": "compounded overnight index", "unit": "index points",
                "currency": "EUR", "adjustment": "realized accrual", "first_date": levels.index[0].date().isoformat(),
                "last_date": levels.index[-1].date().isoformat(), "observations": len(levels),
                "quality_issues": "not point-in-time; EONIA to €STR cutover",
                "stale": (date.today() - levels.index[-1].date()).days > 7,
                "sync": sync_result}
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
        matches = catalog[(catalog["series_id"].str.lower() == identifier.lower()) | (catalog["provider_code"].str.lower() == identifier.lower())]
        choices = {sid: source for sid, source in registered if provider is None or source == provider}
        for item in matches.itertuples():
            if provider is None or item.provider == provider:
                choices.setdefault(item.series_id, item.provider)
        if len(choices) > 1:
            raise ValueError("Ambiguous identifier; specify an exact series ID: " + ", ".join(sorted(choices)))
        if choices:
            if provider is None and re.fullmatch(r"[A-Za-z][A-Za-z0-9]{0,9}", identifier) and next(iter(choices.values())) == "ssga":
                openfigi.unique_us_etf_ticker(identifier.upper(), _request)
            series_id = next(iter(choices))
            if not any(row[0] == series_id for row in registered):
                _register.register_catalog(series_id)
        elif provider == "yahoo":
            safe_id = re.sub(r"[^A-Za-z0-9_]+", "_", identifier.upper()).strip("_")
            series_id = f"YAHOO_{safe_id}"
            _register.register_yahoo_series(series_id, identifier)
        else:
            ticker = identifier.upper()
            if re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", ticker):
                if provider not in (None, "ssga"):
                    raise LookupError("ISIN discovery is currently supported only for State Street NAV")
                ticker = openfigi.us_etf_ticker(ticker, _request)
                return ensure(ticker, provider=provider or "ssga", full=full)
            if provider not in (None, "ssga") or not re.fullmatch(r"[A-Z][A-Z0-9]{0,9}", ticker):
                raise LookupError("Instrument not found among supported providers")
            if provider is None:
                openfigi.unique_us_etf_ticker(ticker, _request)
            series_id = "SSGA_" + ticker + "_NAV"
            try:
                _register.register_ssga_nav(series_id, ticker)
            except RuntimeError as exc:
                if str(exc) == "Provider HTTP error 404":
                    raise LookupError("ETF not found at State Street") from None
                raise

    info = metadata(series_id)
    table, day, value = ("prices", "session_date", "close") if info["kind"] == "market" else ("observations", "observation_date", "value")
    with database.connect() as con:
        initial = con.execute(f"SELECT 1 FROM {table} WHERE series_id = ? AND {value} IS NOT NULL LIMIT 1", [series_id]).fetchone() is None
    result = sync(series_id, full=full or initial)[0]
    if result["status"] != "success":
        raise RuntimeError(f"Synchronization failed for {series_id}: {result.get('error', 'unknown error')}")
    with database.connect() as con:
        first, last, count = con.execute(f"""SELECT min({day}), max({day}), count(*) FROM (
            SELECT {day}, {value} FROM {table} WHERE series_id = ?
            QUALIFY row_number() OVER (PARTITION BY {day} ORDER BY fetched_at DESC, id DESC) = 1
        ) WHERE {value} IS NOT NULL""", [series_id]).fetchone()
    if not count:
        raise RuntimeError(f"No observations downloaded for {series_id}")
    from .api import health
    summary = health().set_index("series_id").loc[series_id]
    return {
        "quality_issues": summary["issues"], "stale": bool(summary["stale"]),
        "series_id": series_id, "provider": info["provider"], "provider_code": info["provider_code"],
        "kind": info["kind"], "value_kind": info["value_kind"], "unit": info["unit"],
        "currency": info["currency"], "adjustment": info["adjustment"],
        "first_date": first.isoformat(), "last_date": last.isoformat(), "observations": count, "sync": result,
    }


def backfill_cboe_put_call(series_id, start, end):
    """Explicitly retrieve dated Cboe daily pages, one request per calendar day."""
    try:
        first, last = date.fromisoformat(start), date.fromisoformat(end)
    except (TypeError, ValueError):
        raise ValueError("start and end must be YYYY-MM-DD dates") from None
    if first < date(2019, 10, 7) or last < first or last >= datetime.now(ZoneInfo("America/New_York")).date():
        raise ValueError("Use a closed date range starting on or after 2019-10-07")
    info = metadata(series_id)
    if info["provider"] != "cboe_put_call" or info["provider_code"] == "SPX":
        raise ValueError("Backfill requires a supported Cboe total, index, equity or ETP ratio")
    started = datetime.now(timezone.utc)
    rows = cboe.fetch_put_call_range(info["provider_code"], first, last, _request)
    quality = validate.observations(rows)
    quality["coverage"] = "explicit Cboe daily-page date range; no calendar completeness guarantee"
    fetched = datetime.now(timezone.utc)
    log = dict(series_id=series_id, provider="cboe_put_call", started_at=started, finished_at=fetched,
               status="success", last_date=max((row["observation_date"] for row in rows), default=None), quality=quality)
    records = [{**row, "series_id": series_id, "fetched_at": fetched} for row in rows]
    counts = database.write_sync(records, log)
    return {"series_id": series_id, "status": "success", **counts, "quality": quality}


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
    derived = "EUR_OVERNIGHT_EONIA_ESTR"
    if series == derived:
        _register.register_catalog(derived)
        sources = ["ECB_EONIA_RATE", "ECB_ESTR_RATE", "ECB_EXR_D_USD_EUR_SP00_A"]
        source_results = sync(sources, full=full, due_only=due_only)
        if any(r["status"] != "success" for r in source_results):
            return [{"series_id": derived, "status": "error", "error": "Source synchronization failed", "sources": source_results}]
        from .api import eur_overnight_index
        try:
            levels = eur_overnight_index()
        except (ValueError, KeyError) as exc:
            return [{"series_id": derived, "status": "error", "error": str(exc), "sources": source_results}]
        return [{"series_id": derived, "status": "success", "observations": len(levels), "quality": levels.attrs, "sources": source_results}]
    if isinstance(series, (list, tuple)) and derived in series:
        if len(series) != len(set(series)):
            raise ValueError("Provide a non-empty list of distinct series identifiers")
        results = []
        for sid in series:
            results.extend(sync(sid, full=full, due_only=due_only))
        return results
    with database.sync_lock():
        return _sync(series, full, due_only)


def _series_due(frequency, status_val, finished, today):
    days = 7 if frequency in ("M", "Q", "S", "A", "SA") else 1
    return status_val != "success" or finished is None or (today - finished.astimezone().date()).days >= days


def _window(rows, field, start, end):
    return [row for row in rows if (not start or start <= row[field]) and row[field] <= end]


def _sync_market(series_id, info, provider, start, end, full, started, db_lock):
    rule = _MARKET_RULES[provider]
    expected_adj = rule.get("adjustment")
    if provider == "cboe" and info["provider_code"] in cboe.STRATEGY_INDICES:
        expected_adj = "total return"
    if info["kind"] != "market" or info["frequency"] != "D" or (expected_adj and info["adjustment"] != expected_adj):
        raise ValueError("Market series definition does not match provider")
    arg = full if rule.get("pass_full") else start
    fetch_fn = PROVIDERS[provider]
    if provider == "alpha_vantage" and fetch_fn is _DEFAULT_AV_FETCH:
        fetch_fn = alpha_vantage.fetch
    data = fetch_fn(info["provider_code"], arg, _request)
    if rule.get("check_definition") and data["definition"] != (info["metadata"] or {}).get("source_definition"):
        raise ValueError(f"{provider} series definition changed; review before syncing")
    actions_raw = data.get("corporate_actions")
    quality = validate.prices(data["prices"], corporate_actions=actions_raw, strict_ohlc=rule.get("strict_ohlc", True))
    if provider == "alpha_vantage" and start and data["prices"]:
        if min(row["session_date"] for row in data["prices"]) > start:
            raise ValueError("Alpha Vantage compact history does not reach the last stored date; use full=True if your plan supports it")
    if "quality" in data:
        quality.update(data["quality"])
    quality["adjustment"] = info["adjustment"]
    fetched = datetime.now(timezone.utc)
    rows = _window(data["prices"], "session_date", start, end)
    records = [{**row, "series_id": series_id, "fetched_at": fetched} for row in rows]
    actions = None
    if rule.get("has_actions") and data.get("corporate_actions"):
        actions = [{**item, "series_id": series_id, "fetched_at": fetched}
                   for item in _window(data["corporate_actions"], "effective_date", start, end)]
    log = dict(series_id=series_id, provider=provider, started_at=started, finished_at=fetched,
               status="success", last_date=max((row["session_date"] for row in records), default=None), quality=quality)
    with db_lock:
        counts = database.write_price_sync(records, log, corporate_actions=actions)
    return {"series_id": series_id, "status": "success", **counts, "quality": quality}


def _sync_macro(series_id, info, provider, start, end, started, request_shared, db_lock):
    if info["kind"] != "macro":
        raise ValueError("Series is not supported by these macro providers")
    rule = _MACRO_RULES.get(provider, {})
    request = request_shared if rule.get("shared_http") else _request
    data = PROVIDERS[provider](info["provider_code"], start, request)
    if data["frequency"] != info["frequency"]:
        raise ValueError("Provider frequency or unit differs from registered definition")
    if rule.get("check_definition"):
        if data["definition"] != (info["metadata"] or {}).get("source_definition"):
            raise ValueError(f"{provider} series definition changed; review before syncing")
    if rule.get("check_unit", True) and data["unit"] != info["unit"]:
        raise ValueError("Provider frequency or unit differs from registered definition")
    quality = validate.observations(data["observations"], relative_moves=provider not in ("ken_french", "aqr", "ny_fed_gscpi", "ny_fed_acm"))
    rows = _window(data["observations"], "observation_date", start, end)
    if rule.get("merge_quality") and "quality" in data:
        quality.update(data["quality"])
    if rule.get("caller_unit") and (info["metadata"] or {}).get("unit_verification") == "caller":
        quality["unit"] = "provided by caller; not independently verified"
    fetched = datetime.now(timezone.utc)
    records = [{**row, "series_id": series_id, "fetched_at": fetched} for row in rows]
    last_date = max((row["observation_date"] for row in records), default=None)
    log = dict(series_id=series_id, provider=provider, started_at=started, finished_at=fetched,
               status="success", last_date=last_date, quality=quality)
    with db_lock:
        counts = database.write_sync(records, log)
    return {"series_id": series_id, "status": "success", **counts, "quality": quality}


def _sync(series, full, due_only):
    today = date.today()
    end = today.isoformat()
    workers = _sync_workers()
    if series is None:
        with database.connect() as con:
            series = [
                row[0]
                for row in con.execute("""
                    SELECT series_id FROM series
                    WHERE provider != 'manual'
                      AND COALESCE(CAST(json_extract(metadata, '$.discontinued') AS BOOLEAN), FALSE) = FALSE
                    ORDER BY series_id
                """).fetchall()
            ]
        if not series:
            return []
    if isinstance(series, str):
        series = [series]
    series = list(series)
    if not series or any(not isinstance(item, str) or not item for item in series) or len(set(series)) != len(series):
        raise ValueError("Provide a non-empty list of distinct series identifiers")
    if due_only:
        recent = {
            sid for sid, freq, st, fin in database.latest_syncs()
            if not _series_due(freq, st, fin, today)
        }
        series = [sid for sid in series if sid not in recent]
    if not series:
        return []

    # Prefetch metadata and latest stored dates in one read connection to avoid
    # thousands of redundant open/close cycles across parallel worker threads.
    infos, latest_dates = database.load_sync_state(series, today)
    groups = {}
    for sid in series:
        info = infos.get(sid)
        key = info["provider"] if info is not None else "__unknown__"
        groups.setdefault(key, []).append(sid)

    db_lock = threading.Lock()
    results_by_id = {}

    def _sync_group(group_ids):
        shared_responses = {}

        def request_shared(url):
            if url not in shared_responses:
                shared_responses[url] = _request(url)
            return shared_responses[url]

        local_results = {}
        for series_id in group_ids:
            started = datetime.now(timezone.utc)
            provider = None
            try:
                info = infos.get(series_id)
                if info is None:
                    raise KeyError(f"Unknown series: {series_id}")
                provider = info["provider"]
                if (info.get("metadata") or {}).get("discontinued"):
                    local_results[series_id] = {"series_id": series_id, "status": "success", "rows_new": 0, "rows_modified": 0, "rows_ignored": 0, "skipped": "discontinued"}
                    continue
                if provider == "manual":
                    raise ValueError("Manual series must be updated via import_manual_csv(), not remote sync")
                if provider not in PROVIDERS:
                    raise ValueError("Unsupported provider")
                last = None if full else latest_dates.get(series_id)
                start = last.isoformat() if last else None
                if provider in _MARKET_RULES:
                    local_results[series_id] = _sync_market(series_id, info, provider, start, end, full, started, db_lock)
                else:
                    local_results[series_id] = _sync_macro(series_id, info, provider, start, end, started, request_shared, db_lock)
            except duckdb.IOException as exc:
                raise RuntimeError(str(exc)) from None
            except Exception as exc:
                error = str(exc) if isinstance(exc, (ValueError, KeyError, RuntimeError)) else f"{type(exc).__name__} during sync"
                for variable in ("FRED_API_KEY", "ALPHA_VANTAGE_API_KEY", "EIA_API_KEY"):
                    key = os.environ.get(variable)
                    if key:
                        error = error.replace(key, "[redacted]")
                log = dict(series_id=series_id, provider=provider, started_at=started,
                           finished_at=datetime.now(timezone.utc), status="error", error=error[:500])
                try:
                    with db_lock:
                        database.write_log(log)
                except duckdb.IOException as lock_exc:
                    raise RuntimeError(str(lock_exc)) from None
                local_results[series_id] = {"series_id": series_id, "status": "error", "error": log["error"]}
        return local_results

    ordered_groups = sorted(groups.values(), key=len, reverse=True)
    if len(ordered_groups) <= 1 or workers == 1:
        for group_ids in ordered_groups:
            results_by_id.update(_sync_group(group_ids))
    else:
        with ThreadPoolExecutor(max_workers=min(workers, len(ordered_groups))) as pool:
            for group_result in pool.map(_sync_group, ordered_groups):
                results_by_id.update(group_result)

    return [results_by_id[sid] for sid in series]


def status():
    """Return synchronization history, most recent first."""
    with database.connect() as con:
        cursor = con.execute("SELECT * FROM sync_logs ORDER BY started_at DESC")
        return pd.DataFrame(cursor.fetchall(), columns=[column[0] for column in cursor.description])


def sync_vintage(series_id, as_of):
    """Save one full FRED end-of-day snapshot; no interpolation between snapshots."""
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
