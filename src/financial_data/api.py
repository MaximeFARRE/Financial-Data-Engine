"""Read-only public access to the local database."""

import json
from datetime import date
import warnings
from importlib.resources import files

import pandas as pd

from .database import connect


def metadata(series_id):
    if series_id == "EUR_OVERNIGHT_EONIA_ESTR":
        return {"series_id": series_id, "name": "EUR overnight EONIA then €STR", "kind": "macro",
                "provider": "computed", "provider_code": series_id, "frequency": "D", "unit": "index points",
                "currency": "EUR", "value_kind": "compounded overnight index", "adjustment": "realized accrual",
                "metadata": {"sources": ["ECB_EONIA_RATE", "ECB_ESTR_RATE", "ECB_EXR_D_USD_EUR_SP00_A"],
                             "cutover": "2019-10-01", "availability": "not point-in-time"}}
    with connect() as con:
        cursor = con.execute("SELECT * FROM series WHERE series_id = ?", [series_id])
        row = cursor.fetchone()
        if row is None:
            raise KeyError(f"Unknown series: {series_id}")
        result = dict(zip([column[0] for column in cursor.description], row))
    if result["metadata"] is not None:
        result["metadata"] = json.loads(result["metadata"])
    return result


def search(query):
    """Return matching series metadata, ordered by identifier."""
    with connect() as con:
        result = con.execute("SELECT * FROM series WHERE contains(lower(series_id), lower(?)) OR contains(lower(name), lower(?)) ORDER BY series_id", [query, query]).fetchdf()
    result["metadata"] = result["metadata"].map(lambda value: json.loads(value) if isinstance(value, str) else None)
    return result


def search_catalog(query=""):
    """Search the bundled, unregistered starter catalog without network or database access."""
    if not isinstance(query, str):
        raise ValueError("Catalog query must be a string")
    with files("financial_data").joinpath("catalog.csv").open(encoding="utf-8") as source:
        result = pd.read_csv(source, dtype=str, keep_default_na=False)
    match = result.apply(lambda column: column.str.contains(query, case=False, regex=False)).any(axis=1)
    return result.loc[match].reset_index(drop=True)


def _read(series_id, start, end, prices=False):
    info = metadata(series_id)
    if prices and info["kind"] != "market":
        raise ValueError(f"Not a market series: {series_id}")
    market = info["kind"] == "market"
    table, date = ("prices", "session_date") if market else ("observations", "observation_date")
    columns = "open, high, low, close, volume, adjusted_close" if prices else ("close" if market else "value")
    sql = f"""SELECT {date} AS date, {columns} FROM {table}
        WHERE series_id = ? AND (?::DATE IS NULL OR {date} >= ?::DATE)
        AND (?::DATE IS NULL OR {date} <= ?::DATE)
        QUALIFY row_number() OVER (PARTITION BY {date} ORDER BY fetched_at DESC, id DESC) = 1
        ORDER BY {date}"""
    with connect() as con:
        frame = con.execute(sql, [series_id, start, start, end, end]).fetchdf().set_index("date")
    return frame


def get(series, start=None, end=None, as_of=None):
    """Return current values or an explicitly collected exact-date FRED snapshot."""
    if as_of is not None:
        try:
            date.fromisoformat(as_of)
        except (TypeError, ValueError):
            raise ValueError("as_of must be a YYYY-MM-DD date") from None
    if isinstance(series, str):
        if series == "EUR_OVERNIGHT_EONIA_ESTR":
            if as_of is not None:
                raise ValueError("No verified point-in-time snapshots for this series")
            result = eur_overnight_index()
            return result.loc[start:end]
        if as_of is None:
            result = _read(series, start, end).iloc[:, 0]
        else:
            warnings.warn("FRED vintage dates are source-reported and do not independently guarantee exact public availability; intraday timing is unknown", UserWarning, stacklevel=2)
            info = metadata(series)
            if info["provider"] != "fred" or info["kind"] != "macro":
                raise ValueError("No verified point-in-time snapshots for this series")
            with connect() as con:
                if con.execute("SELECT version FROM schema_version").fetchone()[0] != 2:
                    raise RuntimeError("Run financial_data.migrate() before reading vintages")
                exists = con.execute("SELECT 1 FROM vintage_snapshots WHERE series_id = ? AND as_of = ?", [series, as_of]).fetchone()
                if not exists:
                    raise ValueError("No exact vintage snapshot for this date; run sync_vintage first")
                result = con.execute("""SELECT observation_date AS date, value FROM vintage_observations
                    WHERE series_id = ? AND as_of = ? AND (?::DATE IS NULL OR observation_date >= ?::DATE)
                    AND (?::DATE IS NULL OR observation_date <= ?::DATE) ORDER BY observation_date""",
                    [series, as_of, start, start, end, end]).fetchdf().set_index("date").iloc[:, 0]
        result.name = series
        return result
    ids = list(series)
    if not ids or any(not isinstance(item, str) for item in ids) or len(set(ids)) != len(ids):
        raise ValueError("Provide a non-empty list of distinct series identifiers")
    return pd.concat([get(item, start, end, as_of=as_of) for item in ids], axis=1).sort_index()


def get_prices(series_id, start=None, end=None):
    """Return OHLCV and adjusted close, retaining missing values and native sessions."""
    return _read(series_id, start, end, prices=True)


def get_corporate_actions(series_id, start=None, end=None):
    """Return verified dividends and splits for a market series, ordered by effective date."""
    info = metadata(series_id)
    if info["kind"] != "market":
        raise ValueError(f"Not a market series: {series_id}")
    sql = """SELECT effective_date, action_type, amount, ratio, currency, source
        FROM corporate_actions
        WHERE series_id = ? AND (?::DATE IS NULL OR effective_date >= ?::DATE)
        AND (?::DATE IS NULL OR effective_date <= ?::DATE)
        QUALIFY row_number() OVER (PARTITION BY action_type, effective_date, source ORDER BY fetched_at DESC) = 1
        ORDER BY effective_date, action_type"""
    with connect() as con:
        return con.execute(sql, [series_id, start, start, end, end]).fetchdf().set_index("effective_date")


def health():
    """Summarize registered series sync status, staleness and recorded quality issues."""
    today = date.today()
    with connect() as con:
        rows = con.execute("""
            SELECT s.series_id, s.provider, s.kind, s.frequency, s.provider_code,
                   l.status AS last_sync_status, l.finished_at AS last_sync_at,
                   coalesce(p.last_date, o.last_date) AS last_data_date,
                   coalesce(p.first_date, o.first_date) AS first_data_date,
                   coalesce(p.observations, o.observations, 0) AS observations,
                   s.value_kind, s.adjustment, s.currency, s.metadata,
                   l.quality, l.error
            FROM series s
            LEFT JOIN (
                SELECT series_id, status, finished_at, quality, error FROM sync_logs
                QUALIFY row_number() OVER (PARTITION BY series_id ORDER BY started_at DESC) = 1
            ) l ON s.series_id = l.series_id
            LEFT JOIN (
                SELECT series_id, min(session_date) AS first_date, max(session_date) AS last_date,
                       count(DISTINCT session_date) AS observations FROM prices GROUP BY series_id
            ) p ON s.series_id = p.series_id AND s.kind = 'market'
            LEFT JOIN (
                SELECT series_id, min(observation_date) AS first_date, max(observation_date) AS last_date,
                       count(*) AS observations FROM (
                    SELECT series_id, observation_date, value FROM observations
                    QUALIFY row_number() OVER (PARTITION BY series_id, observation_date ORDER BY fetched_at DESC, id DESC) = 1
                ) WHERE value IS NOT NULL GROUP BY series_id
            ) o ON s.series_id = o.series_id AND s.kind = 'macro'
            ORDER BY s.series_id
        """).fetchall()
        history = con.execute("SELECT series_id, quality FROM sync_logs WHERE quality IS NOT NULL").fetchall()
    quality_history = {}
    for sid, raw in history:
        q = json.loads(raw)
        for key in ("ohlc_inconsistencies", "large_gaps", "extreme_moves", "adjusted_extreme_moves"):
            if isinstance(q.get(key), dict) and q[key].get("count"):
                quality_history.setdefault(sid, set()).add(key)
    # Period-start dates (M/Q/S/A) naturally trail today by the period length plus publication lag.
    max_data_age_by_freq = {"D": 7, "B": 7, "W": 14, "M": 95, "Q": 270, "S": 275, "SA": 275, "A": 760}
    records = []
    for sid, provider, kind, freq, provider_code, sync_status, sync_at, data_date, first_date, count, value_kind, adjustment, currency, meta_raw, quality_raw, error in rows:
        issues = []
        stale = False
        details = json.loads(meta_raw) if meta_raw else {}
        discontinued = bool(details.get("discontinued"))
        manual = provider == "manual"
        if manual:
            issues.append("manual")
        elif sync_status is None:
            issues.append("never_synced")
            if not discontinued:
                stale = True
        else:
            if sync_status != "success" and not discontinued:
                issues.append("sync_error")
            if sync_at is not None and not discontinued:
                max_age = 45 if freq in ("M", "Q", "S", "SA", "A") else 7
                if (today - sync_at.astimezone().date()).days > max_age:
                    stale = True
                    issues.append("stale")
        if discontinued:
            issues.append("discontinued")
            if details.get("replacement_series_id"):
                issues.append(f"replaced_by={details['replacement_series_id']}")
        issues.extend("historical_" + key for key in sorted(quality_history.get(sid, set())))
        known = details.get("known_quality_issue")
        if provider == "yahoo" and provider_code in ("VBMFX", "LQQ.PA", "CL2.PA"):
            known = {"VBMFX": "2025-08 distribution missing in observed Yahoo history",
                     "LQQ.PA": "historical split-adjustment anomaly around 2015",
                     "CL2.PA": "historical split-adjustment anomalies 2012-2015"}[provider_code]
        if known:
            issues.append("known_quality_issue: " + known)
        if data_date is None:
            issues.append("no_observations")
            if not discontinued and not manual:
                stale = True
        elif not discontinued and not manual:
            max_data_age = max_data_age_by_freq.get(freq, 7)
            if (today - data_date).days > max_data_age:
                issues.append("data_stale")
                stale = True
        if quality_raw:
            q = json.loads(quality_raw)
            for key in ("ohlc_inconsistencies", "large_gaps", "extreme_moves", "adjusted_extreme_moves"):
                if isinstance(q.get(key), dict) and q[key].get("count"):
                    issues.append(f"{key}={q[key]['count']}")
            if q.get("missing_values"):
                issues.append(f"missing_values={q['missing_values']}")
        records.append({
            "series_id": sid, "provider": provider, "kind": kind, "frequency": freq,
            "last_sync_status": sync_status, "last_sync_at": sync_at,
            "first_data_date": first_date, "last_data_date": data_date, "observations": count,
            "currency": currency, "value_kind": value_kind, "adjustment": adjustment, "stale": stale,
            "issues": ", ".join(issues), "error": error,
        })
    sources = {'ECB_EONIA_RATE', 'ECB_ESTR_RATE', 'ECB_EXR_D_USD_EUR_SP00_A'}
    if sources.issubset({item['series_id'] for item in records}):
        source_records = [item for item in records if item['series_id'] in sources]
        issues = ['not_point_in_time', 'benchmark_cutover_2019-10-01']
        if any(item['last_sync_status'] != 'success' for item in source_records):
            issues.append('source_sync_not_successful')
        first, last, count = None, None, 0
        error = None
        try:
            levels = eur_overnight_index()
            first, last, count = levels.index[0].date(), levels.index[-1].date(), len(levels)
        except (KeyError, ValueError) as exc:
            issues.append('calculation_error')
            error = str(exc)
        stale = last is None or (today - last).days > 7
        if stale:
            issues.append('data_stale')
        records.append({'series_id': 'EUR_OVERNIGHT_EONIA_ESTR', 'provider': 'computed',
                        'kind': 'macro', 'frequency': 'D', 'last_sync_status': None,
                        'last_sync_at': None, 'first_data_date': first, 'last_data_date': last,
                        'observations': count, 'currency': 'EUR', 'value_kind': 'compounded overnight index',
                        'adjustment': 'realized accrual', 'stale': stale,
                        'issues': ', '.join(issues), 'error': error})
    return pd.DataFrame(records)


def eur_overnight_index(*, refresh=False):
    """Return realized EUR overnight accrual, EONIA then €STR, base 100 in 1999.

    Set refresh=True to register and synchronize the three ECB source series;
    by default this is a pure local read. Every interval must match the ECB
    reference-rate calendar. The index is not a point-in-time tradable return;
    its 2019-10-01 benchmark change drops EONIA's 8.5bp spread. Dates and
    revisions reflect current source data, not historical publication times.
    """
    if not isinstance(refresh, bool):
        raise ValueError("refresh must be a boolean")
    identifiers = ('ECB_EONIA_RATE', 'ECB_ESTR_RATE', 'ECB_EXR_D_USD_EUR_SP00_A')
    if refresh:
        from .register import register_catalog
        from .sync import sync
        for sid in identifiers:
            try:
                metadata(sid)
            except KeyError:
                register_catalog(sid)
        results = sync(list(identifiers))
        failures = [r for r in results if r['status'] != 'success']
        if failures:
            raise RuntimeError('EUR overnight source sync failed: ' + ', '.join(r['series_id'] for r in failures))
    expected = (('EON/D.EONIA_TO.RATE', 'D', 'PC'),
                ('EST/B.EU000A2X2A25.WT', 'B', 'PC'),
                ('EXR/D.USD.EUR.SP00.A', 'D', 'USD'))
    for sid, (code, frequency, unit) in zip(identifiers, expected):
        info = metadata(sid)
        if (info['provider'], info['provider_code'], info['frequency'], info['unit']) != ('ecb', code, frequency, unit):
            raise ValueError(f"Unexpected source definition for {sid}")
    from .indicators.returns import compound_overnight_index
    eonia, estr, fx = (get(sid) for sid in identifiers)
    start, cutoff = pd.Timestamp('1999-01-04'), pd.Timestamp('2019-10-01')
    calendar = pd.DatetimeIndex(fx.dropna().index)
    calendar = calendar[calendar >= start]
    if len(calendar) < 2 or calendar[0] != start or cutoff not in calendar:
        raise ValueError('ECB calendar must include 1999-01-04 and the 2019-10-01 cutover')
    eonia = eonia.loc[(eonia.index >= start) & (eonia.index < cutoff)]
    estr = estr.loc[(estr.index >= cutoff) & (estr.index < calendar[-1])]
    if estr.empty:
        raise ValueError('€STR source contains no applicable rates')
    rates = pd.concat([eonia, estr]).sort_index()
    # Permit only a trailing publication lag, never fill an interior missing rate.
    while len(calendar) > 1 and calendar[-2] not in rates.index:
        calendar = calendar[:-1]
    if calendar[-1] <= cutoff or (fx.index[-1] - calendar[-1]).days > 7:
        raise ValueError('€STR source is too stale for the ECB calendar')
    rates = rates.loc[rates.index < calendar[-1]]
    result = compound_overnight_index(rates, calendar)
    result.name = 'EUR_OVERNIGHT_EONIA_ESTR'
    result.attrs = {'source_series': identifiers, 'cutover': '2019-10-01',
                    'methodology': 'ACT/360; EONIA then €STR, base 100',
                    'availability': 'realized accrual; not point-in-time',
                    'calendar_last_date': fx.index[-1].isoformat(),
                    'last_date': result.index[-1].date().isoformat()}
    return result
