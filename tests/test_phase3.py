import importlib
import json
import math

import duckdb
import pandas as pd
import pytest

import financial_data as fd
from financial_data.database import database_path, write_prices
from financial_data.providers import alpha_vantage

sync_module = importlib.import_module("financial_data.sync")


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path / "store"))
    fd.init()
    fd.register_series("CPI", "CPI", "fred", "CPI", "M", "Index")
    fd.register_price_series("ABC", "ABC", "ABC", "USD")


def test_explicit_migration_preserves_old_data(db):
    with duckdb.connect(str(database_path())) as con:
        con.execute("DROP TABLE vintage_observations")
        con.execute("DROP TABLE vintage_snapshots")
        con.execute("UPDATE schema_version SET version=1")
    assert fd.metadata("CPI")["provider"] == "fred"
    with duckdb.connect(str(database_path()), read_only=True) as con:
        assert con.execute("SELECT version FROM schema_version").fetchone()[0] == 1
    fd.migrate()
    fd.migrate()
    assert fd.metadata("CPI")["provider"] == "fred"
    with duckdb.connect(str(database_path()), read_only=True) as con:
        assert con.execute("SELECT version FROM schema_version").fetchone()[0] == 2


def test_vintage_exact_day_no_future_revisions_and_idempotence(db, monkeypatch):
    state = {"revision": 100}
    def fetch(code, day, request):
        return {"frequency": "M", "unit": "Index", "observations": [
            {"observation_date": "2020-01-01", "value": state["revision"]}]}
    monkeypatch.setattr(sync_module.fred, "fetch_vintage", fetch)
    assert fd.sync_vintage("CPI", "2020-02-15") == 1
    assert fd.sync_vintage("CPI", "2020-02-15") == 1
    state["revision"] = 110
    assert fd.sync_vintage("CPI", "2020-03-15") == 1
    assert fd.get("CPI", as_of="2020-02-15").iloc[0] == 100
    assert fd.get("CPI", as_of="2020-03-15").iloc[0] == 110
    assert fd.get("CPI").empty
    with pytest.raises(ValueError, match="No exact"):
        fd.get("CPI", as_of="2020-02-16")
    with pytest.raises(ValueError, match="differs"):
        fd.sync_vintage("CPI", "2020-02-15")
    assert fd.get("CPI", as_of="2020-02-15").iloc[0] == 100
    with pytest.raises(ValueError, match="No verified"):
        fd.get("ABC", as_of="2020-02-15")


def test_vintage_provider_query(db, monkeypatch):
    monkeypatch.setenv("FRED_API_KEY", "secret")
    urls = []
    def request(url):
        urls.append(url)
        if "/observations?" in url:
            return json.dumps({"count": 1, "observations": [{"date": "2020-01-01", "value": "10"}]}).encode()
        return json.dumps({"seriess": [{"id": "CPI", "frequency_short": "M", "units": "Index"}]}).encode()
    monkeypatch.setattr(sync_module, "_request", request)
    fd.sync_vintage("CPI", "2020-03-01")
    assert all("realtime_start=2020-03-01" in url and "realtime_end=2020-03-01" in url for url in urls)
    assert fd.get("CPI", as_of="2020-03-01").iloc[0] == 10


def test_prices_sync_and_correction(db, monkeypatch):
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "secret")
    state = {"close": "10", "day": "2024-01-05"}
    def request(url):
        assert "outputsize=compact" in url
        return json.dumps({"Meta Data": {"2. Symbol": "ABC"}, "Time Series (Daily)": {
            state["day"]: {"1. open": "10", "2. high": "12", "3. low": "9", "4. close": state["close"], "5. volume": "100"}}}).encode()
    monkeypatch.setattr(sync_module, "_request", request)
    assert fd.sync("ABC")[0]["rows_new"] == 1
    assert fd.sync("ABC")[0]["rows_ignored"] == 1
    state["close"] = "11"
    assert fd.sync("ABC")[0]["rows_modified"] == 1
    assert fd.get_prices("ABC").iloc[0].close == 11
    assert pd.isna(fd.get_prices("ABC").iloc[0].adjusted_close)
    state["close"] = "15"
    assert fd.sync("ABC")[0]["status"] == "error"
    assert fd.get("ABC").iloc[0] == 11
    state.update(close="11", day="2024-07-05")
    result = fd.sync("ABC")[0]
    assert result["status"] == "error" and "does not reach the last stored date" in result["error"]
    assert fd.get("ABC").tolist() == [11]


def test_prices_error_response(monkeypatch):
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "secret")
    with pytest.raises(ValueError, match="quota"):
        alpha_vantage.fetch("ABC", False, lambda _: b'{"Note":"limit"}')


def test_trailing_indicators_no_future_values(db):
    rows = []
    for day, close in [("2024-01-01", 10), ("2024-01-02", 11), ("2024-01-03", 12), ("2024-01-04", 20)]:
        rows.append(dict(series_id="ABC", session_date=day, close=close, fetched_at="2024-01-05T00:00:00Z"))
    write_prices(rows[:3])
    before = fd.sma("ABC", 2).copy()
    write_prices(rows[3:])
    pd.testing.assert_series_equal(before, fd.sma("ABC", 2).iloc[:3])
    assert fd.sma("ABC", 2).iloc[2] == 11.5
    assert fd.momentum("ABC", 2).iloc[2] == pytest.approx(.2)
    assert fd.volatility("ABC", 2, annualization=1).iloc[2] == pytest.approx(abs(.1 - (12 / 11 - 1)) / math.sqrt(2))
    with pytest.raises(ValueError):
        fd.volatility("ABC", 1)


def test_vintage_rejects_future_period(db, monkeypatch):
    monkeypatch.setattr(sync_module.fred, "fetch_vintage", lambda *args: {
        "frequency": "M", "unit": "Index", "observations": [{"observation_date": "2021-01-01", "value": 1}]})
    with pytest.raises(ValueError, match="future observation"):
        fd.sync_vintage("CPI", "2020-03-01")
    with pytest.raises(ValueError, match="No exact"):
        fd.get("CPI", as_of="2020-03-01")


def test_spread_union_and_zero_denominator(db):
    fd.register_price_series("DEF", "DEF", "DEF", "EUR")
    write_prices([
        dict(series_id="ABC", session_date="2024-01-01", close=0, fetched_at="2024-02-01T00:00:00Z"),
        dict(series_id="ABC", session_date="2024-01-02", close=2, fetched_at="2024-02-01T00:00:00Z"),
        dict(series_id="DEF", session_date="2024-01-02", close=1, fetched_at="2024-02-01T00:00:00Z"),
    ])
    assert pd.isna(fd.momentum("ABC", 1).iloc[1])
    assert pd.isna(fd.spread("ABC", "DEF").iloc[0])
    assert fd.spread("ABC", "DEF").iloc[1] == 1


def test_migration_failure_rolls_back(db, monkeypatch):
    from financial_data import database
    with duckdb.connect(str(database_path())) as con:
        con.execute("DROP TABLE vintage_observations")
        con.execute("DROP TABLE vintage_snapshots")
        con.execute("UPDATE schema_version SET version=1")
    original = database._create_vintage_tables
    def fail_after_creation(con):
        original(con)
        raise RuntimeError("simulated failure")
    monkeypatch.setattr(database, "_create_vintage_tables", fail_after_creation)
    with pytest.raises(RuntimeError, match="simulated failure"):
        fd.migrate()
    with duckdb.connect(str(database_path()), read_only=True) as con:
        assert con.execute("SELECT version FROM schema_version").fetchone()[0] == 1
        assert con.execute("SELECT count(*) FROM information_schema.tables WHERE table_name='vintage_snapshots'").fetchone()[0] == 0
    assert fd.metadata("CPI")["provider"] == "fred"
