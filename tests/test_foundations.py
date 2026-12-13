from datetime import datetime, timezone
import os
import subprocess
import sys

import duckdb
import pandas as pd
import pytest

import financial_data as fd
from financial_data.database import database_path, write_observations, write_prices, write_series


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path / "data"))
    fd.init()
    write_series(dict(series_id="CPI", name="Inflation", kind="macro", provider="test", provider_code="CPI", frequency="monthly", unit="index", metadata={"note": "fiction"}))
    write_series(dict(series_id="INDEX", name="Index", kind="market", provider="test", provider_code="IDX", currency="EUR", value_kind="price", adjustment="unadjusted"))
    return database_path()


def obs(value, fetched="2024-02-01T00:00:00Z", **extra):
    return dict(series_id="CPI", observation_date="2024-01-01", value=value, fetched_at=fetched, **extra)


def test_initialization_and_read_errors(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path / "missing"))
    with pytest.raises(FileNotFoundError):
        fd.get("CPI")
    assert not database_path().parent.exists()
    fd.init()
    with pytest.raises(FileExistsError):
        fd.init()
    with pytest.raises(KeyError):
        fd.metadata("missing")
    with pytest.raises(KeyError):
        fd.get("CPI", as_of="2024-01-01")


def test_revisions_idempotence_and_atomicity(db):
    write_observations([obs(100)])
    write_observations([obs(100, "2024-02-02T00:00:00Z")])
    write_observations([obs(102, "2024-03-01T00:00:00Z", vintage_date="2024-02-29")])
    with duckdb.connect(str(db), read_only=True) as con:
        assert con.execute("SELECT count(*) FROM observations").fetchone()[0] == 2
    assert fd.get("CPI").iloc[0] == 102
    with pytest.raises(ValueError):
        write_observations([dict(obs(103, "2024-04-01T00:00:00Z"), observation_date="2024-02-01"), obs(99, "2024-01-01T00:00:00Z")])
    assert len(fd.get("CPI")) == 1
    with pytest.raises(ValueError):
        write_series(dict(series_id="CPI", name="Changed", kind="macro", provider="test", provider_code="CPI"))


def test_sessions_union_and_metadata(db):
    write_observations([obs(100)])
    write_prices([dict(series_id="INDEX", session_date=d, close=v, fetched_at="2024-02-01T00:00:00Z") for d, v in [("2024-01-05", 10), ("2024-01-08", 11)]])
    prices = fd.get_prices("INDEX")
    assert list(prices.index.day) == [5, 8]
    assert prices.volume.isna().all()
    combined = fd.get(["CPI", "INDEX"])
    assert list(combined.index.day) == [1, 5, 8]
    assert pd.isna(combined.loc["2024-01-05", "CPI"])
    assert fd.get("INDEX", start="2024-01-08").iloc[0] == 11
    assert fd.metadata("CPI")["metadata"] == {"note": "fiction"}
    assert list(fd.search("inflation").series_id) == ["CPI"]
    with pytest.raises(ValueError):
        fd.get_prices("CPI")


def test_search_handles_null_metadata(db):
    all_rows = fd.search("")
    assert list(all_rows["series_id"]) == ["CPI", "INDEX"]
    assert all_rows.set_index("series_id")["metadata"].to_dict() == {"CPI": {"note": "fiction"}, "INDEX": None}
    only_null = fd.search("Index")
    assert list(only_null["series_id"]) == ["INDEX"]
    assert only_null.iloc[0]["metadata"] is None
    assert fd.search("does_not_exist").empty


def test_install_import_outside_project(tmp_path):
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    result = subprocess.run([sys.executable, "-c", "import financial_data; print(financial_data.__version__)"], cwd=tmp_path, env=env, text=True, capture_output=True, check=True)
    assert result.stdout.strip() == "0.1.0"


def test_price_corrections_and_schema_version(db):
    price = dict(series_id="INDEX", session_date="2024-01-05", close=10, fetched_at="2024-01-06T00:00:00Z")
    write_prices([price, price])
    write_prices([dict(price, close=12, fetched_at="2024-01-07T00:00:00Z")])
    assert fd.get("INDEX").iloc[0] == 12
    with duckdb.connect(str(db)) as con:
        assert con.execute("SELECT count(*) FROM prices").fetchone()[0] == 2
        con.execute("UPDATE schema_version SET version = 3")
    with pytest.raises(RuntimeError, match="schema version"):
        fd.get("INDEX")
    with duckdb.connect(str(db), read_only=True) as con:
        assert con.execute("SELECT version FROM schema_version").fetchone()[0] == 3
