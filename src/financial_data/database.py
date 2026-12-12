"""Explicit local database initialization and small internal persistence helpers."""

import json
from contextlib import contextmanager
from datetime import date
import os
from pathlib import Path

import duckdb


SERIES_FIELDS = ("series_id", "name", "kind", "provider", "provider_code", "frequency",
                 "unit", "currency", "calendar", "timezone", "value_kind", "adjustment", "metadata")
OBS_FIELDS = ("series_id", "observation_date", "value", "status", "vintage_date", "published_at")
PRICE_FIELDS = ("series_id", "session_date", "open", "high", "low", "close", "volume", "adjusted_close", "quality")


def database_path():
    return Path(os.environ.get("FINANCIAL_DATA_HOME", "~/.financial_data")).expanduser() / "financial_data.duckdb"


def connect():
    """Open an existing database for reading without creating or migrating it."""
    path = database_path()
    if not path.is_file():
        raise FileNotFoundError(f"Database not initialized: {path}. Call financial_data.init() first.")
    con = duckdb.connect(str(path), read_only=True)
    try:
        version = con.execute("SELECT version FROM schema_version").fetchall()
        if version not in ([(1,)], [(2,)]):
            raise RuntimeError("Unsupported database schema version")
    except Exception:
        con.close()
        raise
    return con


@contextmanager
def sync_lock():
    """Claim one sync run per database without holding a DuckDB write connection."""
    path = database_path()
    if not path.is_file():
        raise FileNotFoundError(f"Database not initialized: {path}. Call financial_data.init() first.")
    # The OS releases the lock when the file closes, even if the process exits.
    with path.with_name(f"{path.name}.sync.lock").open("ab") as lock:
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError("Could not acquire the sync lock for this database") from error
        yield


def latest_syncs():
    """Return the last recorded sync attempt for every registered series."""
    with connect() as con:
        return con.execute("""SELECT s.series_id, s.frequency, l.status, l.finished_at
            FROM series s LEFT JOIN (
                SELECT series_id, status, finished_at FROM sync_logs
                QUALIFY row_number() OVER (PARTITION BY series_id ORDER BY started_at DESC) = 1
            ) l ON s.series_id = l.series_id ORDER BY s.series_id""").fetchall()


def latest_data_date(series_id, kind, through):
    with connect() as con:
        if kind == "market":
            return con.execute("""SELECT max(session_date) FROM prices
                WHERE series_id = ? AND session_date <= ?""", [series_id, through]).fetchone()[0]
        return con.execute("""SELECT max(observation_date) FROM observations
            WHERE series_id = ? AND value IS NOT NULL AND observation_date <= ?""", [series_id, through]).fetchone()[0]


def load_sync_state(series_ids, through):
    """Fetch series metadata and latest stored dates in a single read-only connection."""
    if not series_ids:
        return {}, {}
    placeholders = ", ".join("?" for _ in series_ids)
    with connect() as con:
        cursor = con.execute(f"SELECT * FROM series WHERE series_id IN ({placeholders})", list(series_ids))
        columns = [column[0] for column in cursor.description]
        infos = {}
        for row in cursor.fetchall():
            item = dict(zip(columns, row))
            if item["metadata"] is not None:
                item["metadata"] = json.loads(item["metadata"])
            infos[item["series_id"]] = item
        latest = {}
        market_ids = [sid for sid, info in infos.items() if info["kind"] == "market"]
        macro_ids = [sid for sid, info in infos.items() if info["kind"] == "macro"]
        if market_ids:
            m_ph = ", ".join("?" for _ in market_ids)
            for sid, day in con.execute(
                f"SELECT series_id, max(session_date) FROM prices WHERE series_id IN ({m_ph}) AND session_date <= ? GROUP BY series_id",
                [*market_ids, through],
            ).fetchall():
                latest[sid] = day
        if macro_ids:
            o_ph = ", ".join("?" for _ in macro_ids)
            for sid, day in con.execute(
                f"SELECT series_id, max(observation_date) FROM observations WHERE series_id IN ({o_ph}) AND value IS NOT NULL AND observation_date <= ? GROUP BY series_id",
                [*macro_ids, through],
            ).fetchall():
                latest[sid] = day
    return infos, latest


def init():
    """Create the initial schema explicitly; never modify an existing database."""
    path = database_path()
    if path.exists():
        raise FileExistsError(f"Database already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    try:
        con.execute("BEGIN TRANSACTION")
        con.execute("CREATE TABLE schema_version (version INTEGER NOT NULL); INSERT INTO schema_version VALUES (2)")
        con.execute("CREATE SEQUENCE version_ids START 1")
        con.execute("""CREATE TABLE series (
            series_id VARCHAR PRIMARY KEY, name VARCHAR NOT NULL, kind VARCHAR NOT NULL CHECK (kind IN ('macro', 'market')),
            provider VARCHAR NOT NULL, provider_code VARCHAR NOT NULL, frequency VARCHAR, unit VARCHAR,
            currency VARCHAR, calendar VARCHAR, timezone VARCHAR, value_kind VARCHAR, adjustment VARCHAR, metadata JSON)""")
        con.execute("""CREATE TABLE observations (
            id BIGINT PRIMARY KEY DEFAULT nextval('version_ids'), series_id VARCHAR NOT NULL REFERENCES series(series_id),
            observation_date DATE NOT NULL, value DOUBLE, status VARCHAR, vintage_date DATE,
            published_at TIMESTAMPTZ, fetched_at TIMESTAMPTZ NOT NULL)""")
        con.execute("""CREATE TABLE prices (
            id BIGINT PRIMARY KEY DEFAULT nextval('version_ids'), series_id VARCHAR NOT NULL REFERENCES series(series_id),
            session_date DATE NOT NULL, open DOUBLE, high DOUBLE, low DOUBLE, close DOUBLE, volume DOUBLE,
            adjusted_close DOUBLE, quality VARCHAR, fetched_at TIMESTAMPTZ NOT NULL)""")
        con.execute("""CREATE TABLE corporate_actions (
            series_id VARCHAR NOT NULL REFERENCES series(series_id), action_type VARCHAR NOT NULL,
            effective_date DATE NOT NULL, amount DOUBLE, ratio DOUBLE, currency VARCHAR, source VARCHAR NOT NULL,
            fetched_at TIMESTAMPTZ NOT NULL)""")
        con.execute("""CREATE TABLE sync_logs (
            provider VARCHAR, series_id VARCHAR, started_at TIMESTAMPTZ NOT NULL, finished_at TIMESTAMPTZ,
            status VARCHAR NOT NULL, rows_new INTEGER, rows_modified INTEGER, rows_ignored INTEGER,
            last_date DATE, error VARCHAR, quality JSON)""")
        _create_vintage_tables(con)
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()
    return path



def _create_vintage_tables(con):
    con.execute("""CREATE TABLE vintage_snapshots (
        series_id VARCHAR NOT NULL REFERENCES series(series_id), as_of DATE NOT NULL,
        fetched_at TIMESTAMPTZ NOT NULL, PRIMARY KEY (series_id, as_of))""")
    con.execute("""CREATE TABLE vintage_observations (
        series_id VARCHAR NOT NULL, as_of DATE NOT NULL, observation_date DATE NOT NULL,
        value DOUBLE, PRIMARY KEY (series_id, as_of, observation_date),
        FOREIGN KEY (series_id, as_of) REFERENCES vintage_snapshots(series_id, as_of))""")


def migrate():
    """Explicitly migrate version 1 to version 2; never run on reads."""
    with _write_connection() as con:
        version = con.execute("SELECT version FROM schema_version").fetchone()[0]
        if version == 2:
            return
        if version != 1:
            raise RuntimeError("Unsupported database schema version")
        con.execute("BEGIN TRANSACTION")
        try:
            _create_vintage_tables(con)
            con.execute("UPDATE schema_version SET version = 2")
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise


def write_vintage(series_id, as_of, fetched_at, records):
    """Write a complete official snapshot atomically without overwriting history."""
    with _write_connection() as con:
        if con.execute("SELECT version FROM schema_version").fetchone()[0] != 2:
            raise RuntimeError("Run financial_data.migrate() before storing vintages")
        con.execute("BEGIN TRANSACTION")
        try:
            exists = con.execute("SELECT 1 FROM vintage_snapshots WHERE series_id = ? AND as_of = ?", [series_id, as_of]).fetchone()
            if exists:
                previous = con.execute("SELECT observation_date, value FROM vintage_observations WHERE series_id = ? AND as_of = ? ORDER BY observation_date", [series_id, as_of]).fetchall()
                incoming = sorted((date.fromisoformat(r["observation_date"]), r["value"]) for r in records)
                if previous != incoming:
                    raise ValueError("Existing vintage snapshot differs; no overwrite performed")
            else:
                con.execute("INSERT INTO vintage_snapshots VALUES (?, ?, ?)", [series_id, as_of, fetched_at])
                if records:
                    con.executemany("INSERT INTO vintage_observations VALUES (?, ?, ?, ?)", [(series_id, as_of, r["observation_date"], r["value"]) for r in records])
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise


def _write_connection():
    # Check existence before opening writable so a missing path is never created implicitly.
    path = database_path()
    if not path.is_file():
        raise FileNotFoundError(f"Database not initialized: {path}. Call financial_data.init() first.")
    con = duckdb.connect(str(path))
    try:
        version = con.execute("SELECT version FROM schema_version").fetchall()
        if version not in ([(1,)], [(2,)]):
            raise RuntimeError("Unsupported database schema version")
    except Exception:
        con.close()
        raise
    return con


def write_series(record):
    """Insert one immutable series definition. Identical registrations are harmless."""
    values = [record.get(field) for field in SERIES_FIELDS]
    if values[-1] is not None:
        values[-1] = json.dumps(values[-1], sort_keys=True)
    with _write_connection() as con:
        existing = con.execute("SELECT " + ", ".join(SERIES_FIELDS) + " FROM series WHERE series_id = ?", [values[0]]).fetchone()
        if existing:
            old = list(existing)
            if old[-1] is not None:
                old[-1] = json.dumps(json.loads(old[-1]), sort_keys=True)
            if old != values:
                raise ValueError(f"Series definition is immutable: {values[0]}")
            return
        con.execute("INSERT INTO series VALUES (" + ", ".join("?" for _ in values) + ")", values)


def _write_versions(table, fields, records, kind, log=None, corporate_actions=None):
    """Append changes only; repeated identical latest versions are ignored."""
    with _write_connection() as con:
        con.execute("BEGIN TRANSACTION")
        try:
            counts = {"rows_new": 0, "rows_modified": 0, "rows_ignored": 0}
            # Provider batches normally contain one row per series and date. Process
            # those as a set; preserve sequential version semantics for duplicates.
            if records and _write_unique_batch(con, table, fields, records, kind, counts):
                if corporate_actions:
                    _write_corporate_actions(con, corporate_actions)
                if log is not None:
                    _insert_log(con, {**log, **counts})
                con.execute("COMMIT")
                return counts
            for record in records:
                values = [record.get(field) for field in fields]
                if record.get("fetched_at") is None:
                    raise ValueError("fetched_at is required")
                row = con.execute("SELECT kind FROM series WHERE series_id = ?", [values[0]]).fetchone()
                if row is None or row[0] != kind:
                    raise ValueError(f"Unknown series or incorrect kind: {values[0]}")
                latest = con.execute(
                    f"SELECT {', '.join(fields[2:])}, fetched_at FROM {table} WHERE series_id = ? AND {fields[1]} = ? ORDER BY fetched_at DESC, id DESC LIMIT 1",
                    values[:2],
                ).fetchone()
                if latest is not None:
                    # Compare using DuckDB's own typed values, including NULL semantics.
                    equal = con.execute("SELECT " + " AND ".join("? IS NOT DISTINCT FROM ?" for _ in fields[2:]),
                                        [item for pair in zip(latest[:-1], values[2:]) for item in pair]).fetchone()[0]
                    if equal:
                        counts["rows_ignored"] += 1
                        continue
                    if con.execute("SELECT ?::TIMESTAMPTZ <= ?::TIMESTAMPTZ", [record['fetched_at'], latest[-1]]).fetchone()[0]:
                        raise ValueError("Changed versions require a later fetched_at")
                counts["rows_modified" if latest is not None else "rows_new"] += 1
                cols = (*fields, "fetched_at")
                con.execute(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})", values + [record["fetched_at"]])
            if corporate_actions:
                _write_corporate_actions(con, corporate_actions)
            if log is not None:
                _insert_log(con, {**log, **counts})
            con.execute("COMMIT")
            return counts
        except Exception:
            con.execute("ROLLBACK")
            raise


def _write_corporate_actions(con, actions):
    """Insert new or changed corporate actions idempotently inside a transaction."""
    for action in actions:
        series_id = action["series_id"]
        latest = con.execute(
            """SELECT amount, ratio, currency FROM corporate_actions
            WHERE series_id = ? AND action_type = ? AND effective_date = ?::DATE AND source = ?
            ORDER BY fetched_at DESC LIMIT 1""",
            [series_id, action["action_type"], action["effective_date"], action["source"]],
        ).fetchone()
        if latest is not None:
            equal = con.execute(
                "SELECT ? IS NOT DISTINCT FROM ? AND ? IS NOT DISTINCT FROM ? AND ? IS NOT DISTINCT FROM ?",
                [latest[0], action.get("amount"), latest[1], action.get("ratio"), latest[2], action.get("currency")],
            ).fetchone()[0]
            if equal:
                continue
        con.execute(
            """INSERT INTO corporate_actions (series_id, action_type, effective_date, amount, ratio, currency, source, fetched_at)
            VALUES (?, ?, ?::DATE, ?, ?, ?, ?, ?)""",
            [series_id, action["action_type"], action["effective_date"], action.get("amount"),
             action.get("ratio"), action.get("currency"), action["source"], action["fetched_at"]],
        )


def _write_unique_batch(con, table, fields, records, kind, counts):
    """Write unique series/date batches with the same checks as individual rows."""
    import pandas as pd

    columns = (*fields, "fetched_at")
    frame = pd.DataFrame([{field: row.get(field) for field in columns} for row in records], dtype=object)
    con.register("batch_input", frame)
    # Cast before checking duplicates and equality, as the row-by-row path does.
    types = {row[1]: row[2] for row in con.execute(f"PRAGMA table_info('{table}')").fetchall()}
    casts = ", ".join(f'CAST("{col}" AS {types[col]}) AS "{col}"' for col in columns)
    con.execute(f"CREATE TEMP TABLE batch_rows AS SELECT {casts} FROM batch_input")
    date_field = fields[1]
    if con.execute(f"SELECT 1 FROM batch_rows GROUP BY series_id, {date_field} HAVING count(*) > 1 LIMIT 1").fetchone():
        return False
    if con.execute("SELECT 1 FROM batch_rows WHERE fetched_at IS NULL LIMIT 1").fetchone():
        raise ValueError("fetched_at is required")
    if con.execute("SELECT 1 FROM batch_rows b LEFT JOIN series s USING (series_id) WHERE s.series_id IS NULL OR s.kind <> ? LIMIT 1", [kind]).fetchone():
        raise ValueError("Unknown series or incorrect kind")
    equality = " AND ".join(f'b."{col}" IS NOT DISTINCT FROM old."{col}"' for col in fields[2:])
    con.execute(f"""CREATE TEMP TABLE batch_classified AS
        SELECT b.*, old.id IS NOT NULL AS existed,
               old.id IS NOT NULL AND ({equality}) AS unchanged,
               old.fetched_at AS previous_fetch
        FROM batch_rows b LEFT JOIN (
            SELECT * FROM {table}
            WHERE series_id IN (SELECT DISTINCT series_id FROM batch_rows)
              AND {date_field} >= (SELECT min({date_field}) FROM batch_rows)
              AND {date_field} <= (SELECT max({date_field}) FROM batch_rows)
            QUALIFY row_number() OVER (PARTITION BY series_id, {date_field} ORDER BY fetched_at DESC, id DESC) = 1
        ) old ON b.series_id = old.series_id AND b.{date_field} = old.{date_field}""")
    if con.execute("SELECT 1 FROM batch_classified WHERE existed AND NOT unchanged AND fetched_at <= previous_fetch LIMIT 1").fetchone():
        raise ValueError("Changed versions require a later fetched_at")
    new, modified, ignored = con.execute("""SELECT count(*) FILTER (WHERE NOT existed),
        count(*) FILTER (WHERE existed AND NOT unchanged), count(*) FILTER (WHERE unchanged)
        FROM batch_classified""").fetchone()
    counts.update(rows_new=new, rows_modified=modified, rows_ignored=ignored)
    names = ", ".join('"' + col + '"' for col in columns)
    con.execute(f"INSERT INTO {table} ({names}) SELECT {names} FROM batch_classified WHERE NOT unchanged")
    return True


def _insert_log(con, log):
    fields = ("provider", "series_id", "started_at", "finished_at", "status", "rows_new", "rows_modified", "rows_ignored", "last_date", "error", "quality")
    values = [json.dumps(log.get(field)) if field == "quality" and log.get(field) is not None else log.get(field) for field in fields]
    con.execute("INSERT INTO sync_logs (" + ", ".join(fields) + ") VALUES (" + ", ".join("?" for _ in fields) + ")", values)


def write_log(log):
    with _write_connection() as con:
        _insert_log(con, log)


def write_sync(records, log):
    return _write_versions("observations", OBS_FIELDS, records, "macro", log)


def write_observations(records):
    _write_versions("observations", OBS_FIELDS, records, "macro")


def write_prices(records):
    _write_versions("prices", PRICE_FIELDS, records, "market")


def write_price_sync(records, log, corporate_actions=None):
    return _write_versions("prices", PRICE_FIELDS, records, "market", log, corporate_actions=corporate_actions)


def set_series_discontinued(series_id, discontinued=True, *, reason=None, replacement=None):
    """Mark or unmark a registered series as discontinued in its lifecycle metadata."""
    if not isinstance(discontinued, bool):
        raise ValueError("discontinued must be a boolean")
    with _write_connection() as con:
        row = con.execute("SELECT metadata FROM series WHERE series_id = ?", [series_id]).fetchone()
        if row is None:
            raise KeyError(f"Unknown series: {series_id}")
        meta = json.loads(row[0]) if row[0] else {}
        if discontinued:
            meta["discontinued"] = True
            if reason is not None:
                meta["discontinued_reason"] = str(reason)
            if replacement is not None:
                meta["replacement_series_id"] = str(replacement)
        else:
            meta.pop("discontinued", None)
            meta.pop("discontinued_reason", None)
            meta.pop("replacement_series_id", None)
        con.execute("UPDATE series SET metadata = ? WHERE series_id = ?", [json.dumps(meta), series_id])
        return meta
