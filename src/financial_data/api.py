"""Read-only public access to the local database."""

import json
from datetime import date
import warnings
from importlib.resources import files

import pandas as pd

from .database import connect


def metadata(series_id):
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
    result["metadata"] = result["metadata"].map(lambda value: json.loads(value) if value is not None else None)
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
            SELECT s.series_id, s.provider, s.kind, s.frequency,
                   l.status AS last_sync_status, l.finished_at AS last_sync_at,
                   coalesce(p.last_date, o.last_date) AS last_data_date,
                   l.quality, l.error
            FROM series s
            LEFT JOIN (
                SELECT series_id, status, finished_at, quality, error FROM sync_logs
                QUALIFY row_number() OVER (PARTITION BY series_id ORDER BY started_at DESC) = 1
            ) l ON s.series_id = l.series_id
            LEFT JOIN (
                SELECT series_id, max(session_date) AS last_date FROM prices GROUP BY series_id
            ) p ON s.series_id = p.series_id AND s.kind = 'market'
            LEFT JOIN (
                SELECT series_id, max(observation_date) AS last_date FROM observations WHERE value IS NOT NULL GROUP BY series_id
            ) o ON s.series_id = o.series_id AND s.kind = 'macro'
            ORDER BY s.series_id
        """).fetchall()
    records = []
    for sid, provider, kind, freq, sync_status, sync_at, data_date, quality_raw, error in rows:
        issues = []
        stale = False
        if sync_status is None:
            issues.append("never_synced")
            stale = True
        else:
            if sync_status != "success":
                issues.append("sync_error")
            if sync_at is not None:
                max_age = 45 if freq in ("M", "Q", "S", "SA", "A") else 7
                if (today - sync_at.astimezone().date()).days > max_age:
                    stale = True
                    issues.append("stale")
        if quality_raw:
            q = json.loads(quality_raw)
            for key in ("ohlc_inconsistencies", "large_gaps", "extreme_moves"):
                if isinstance(q.get(key), dict) and q[key].get("count"):
                    issues.append(f"{key}={q[key]['count']}")
            if q.get("missing_values"):
                issues.append(f"missing_values={q['missing_values']}")
        records.append({
            "series_id": sid, "provider": provider, "kind": kind, "frequency": freq,
            "last_sync_status": sync_status, "last_sync_at": sync_at,
            "last_data_date": data_date, "stale": stale,
            "issues": ", ".join(issues), "error": error,
        })
    return pd.DataFrame(records)
