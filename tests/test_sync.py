import importlib
import json
from datetime import date, datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import duckdb
import pytest

import financial_data as fd
from financial_data import database
from financial_data.database import database_path
from financial_data.providers import ecb, fred

sync_module = importlib.import_module("financial_data.sync")

FRED_META = {"seriess": [{"id": "CPI", "frequency_short": "M", "units": "Index"}]}
ECB_CSV = b'''KEY,FREQ,TIME_PERIOD,OBS_VALUE,OBS_STATUS,UNIT,UNIT_MULT
EXR.M.USD.EUR.SP00.A,M,2024-01,1.10,A,USD,0
EXR.M.USD.EUR.SP00.A,M,2024-02,1.20,P,USD,0
'''


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("FRED_API_KEY", "test-secret")
    fd.init()
    fd.register_series("CPI", "Index", "fred", "CPI", "M", "Index")
    fd.register_series("EURUSD", "EUR USD", "ecb", "EXR/M.USD.EUR.SP00.A", "M", "USD")


def test_fred_pagination_and_missing(monkeypatch):
    monkeypatch.setenv("FRED_API_KEY", "secret")
    urls = []
    def request(url):
        urls.append(url)
        if "/observations?" not in url:
            return json.dumps(FRED_META).encode()
        offset = int(parse_qs(urlparse(url).query)["offset"][0])
        row = {"date": "2024-01-01", "value": "."} if offset == 0 else {"date": "2024-02-01", "value": "2.5"}
        return json.dumps({"count": 2, "observations": [row]}).encode()
    result = fred.fetch("CPI", "2024-01-01", request)
    assert [r["value"] for r in result["observations"]] == [None, 2.5]
    assert len(urls) == 3
    assert "observation_start=2024-01-01" in urls[-1]


def test_remote_fred_search_is_paged_and_does_not_register(setup, monkeypatch):
    urls = []
    def request(url):
        urls.append(url)
        return json.dumps({"count": 15, "seriess": [{"id": "UNRATE", "title": "Unemployment", "frequency_short": "M", "units": "Percent"}]}).encode()
    monkeypatch.setattr(sync_module, "_request", request)
    page = fd.search_fred("unemployment rate", limit=1, offset=2)
    assert page["count"] == 15 and page["series"][0]["id"] == "UNRATE"
    assert parse_qs(urlparse(urls[0]).query)["offset"] == ["2"]
    assert fd.search("UNRATE").empty
    with pytest.raises(ValueError):
        fd.search_fred("x", limit=1001)


def test_sync_without_arguments_selects_registered_series(setup, monkeypatch):
    def request(url):
        if "data-api.ecb" in url:
            return ECB_CSV
        if "/observations?" not in url:
            return json.dumps(FRED_META).encode()
        return json.dumps({"count": 1, "observations": [{"date": "2024-01-01", "value": "100"}]}).encode()
    monkeypatch.setattr(sync_module, "_request", request)
    assert [r["series_id"] for r in fd.sync()] == ["CPI", "EURUSD"]


def test_catalog_is_distinct_from_registration_and_download(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    found = fd.search_catalog("HICP")
    assert len(found) > 100 and found.series_id.is_unique
    item = found.iloc[0]
    fd.init()
    assert fd.search(item.series_id).empty
    fd.register_catalog(item.series_id)
    fd.register_catalog(item.series_id)
    assert fd.metadata(item.series_id)["provider_code"] == item.provider_code
    assert fd.get(item.series_id).empty
    with pytest.raises(KeyError):
        fd.register_catalog("DOES_NOT_EXIST")


def test_ecb_discovery_keeps_source_codes_and_metadata(monkeypatch):
    csv_data = b'KEY,FREQ,UNIT,TITLE_COMPL,TIME_PERIOD\nEXR.D.USD.EUR.SP00.A,D,USD,US Dollar per Euro,2024-01-01\n'
    urls = []
    def request(url):
        urls.append(url)
        return csv_data
    monkeypatch.setattr(sync_module, "_request", request)
    item = fd.search_ecb("EXR", "D..EUR.SP00.A")[0]
    assert item["provider_code"] == "EXR/D.USD.EUR.SP00.A"
    assert item["unit"] == "USD" and item["frequency"] == "D"
    assert "lastNObservations=1" in urls[0]
    with pytest.raises(ValueError):
        fd.search_ecb("../EXR", "D..EUR.SP00.A")


def test_dbnomics_discovery_is_paged_and_checks_dataset(monkeypatch):
    response = {"series": {"num_found": 42, "docs": [{"provider_code": "IMF", "dataset_code": "CPI", "series_code": "M.US.PCPI_IX"}]}}
    monkeypatch.setattr(sync_module, "_request", lambda url: json.dumps(response).encode())
    page = fd.search_dbnomics("IMF", "CPI", limit=2, offset=4)
    assert page["count"] == 42 and page["offset"] == 4
    assert page["series"][0]["series_code"] == "M.US.PCPI_IX"
    response["series"]["docs"][0]["dataset_code"] = "OTHER"
    with pytest.raises(ValueError, match="different dataset"):
        fd.search_dbnomics("IMF", "CPI")


def test_ecb_format_and_series_guard():
    result = ecb.fetch("EXR/M.USD.EUR.SP00.A", None, lambda url: ECB_CSV)
    assert result["observations"][0] == {"observation_date": "2024-01-01", "value": 1.1, "status": "A"}
    assert ecb._date("2023-Q4") == "2023-10-01"
    with pytest.raises(ValueError):
        ecb.fetch("EXR/M.USD.EUR.SP00.A", None, lambda url: ECB_CSV.replace(b"EXR.M.USD", b"EXR.M.GBP"))
    with pytest.raises(ValueError):
        ecb._date("2024-W01")


def test_sync_idempotence_revisions_errors_and_full(setup, monkeypatch):
    state = {"value": 100, "urls": [], "bad": False}
    def request(url):
        state["urls"].append(url)
        if "data-api.ecb" in url:
            return ECB_CSV
        if "/observations?" not in url:
            return json.dumps(FRED_META).encode()
        rows = [{"date": "2024-01-01", "value": str(state["value"])}]
        if state["bad"]:
            rows.append(rows[0])
        return json.dumps({"count": len(rows), "observations": rows}).encode()
    monkeypatch.setattr(sync_module, "_request", request)
    first = fd.sync(["CPI", "EURUSD"])
    assert [x["rows_new"] for x in first] == [1, 2]
    repeat = fd.sync(["CPI", "EURUSD"])
    assert [x["rows_ignored"] for x in repeat] == [1, 1]
    assert any("observation_start=2024-01-01" in u for u in state["urls"])
    assert any("startPeriod=2024-02-01" in u for u in state["urls"])
    state["value"] = 101
    assert fd.sync("CPI")[0]["rows_modified"] == 1
    assert fd.get("CPI").iloc[0] == 101
    state["bad"] = True
    result = fd.sync("CPI", full=True)
    assert result[0]["status"] == "error"
    assert "Duplicate" in result[0]["error"]
    assert "observation_start" not in state["urls"][-1]
    assert fd.get("CPI").iloc[0] == 101
    with duckdb.connect(str(database_path()), read_only=True) as con:
        assert con.execute("SELECT count(*) FROM observations WHERE series_id='CPI'").fetchone()[0] == 2
    assert len(fd.status()) == 6


def test_due_sync_uses_last_attempt_and_manual_sync_bypasses_cadence(setup, monkeypatch):
    fd.register_series("DAILY", "Daily", "fred", "DLY", "D", "Index")
    fd.register_series("FAILED", "Failed", "fred", "ERR", "M", "Index")
    for series_id, age, status in [
        ("DAILY", 1, "success"), ("CPI", 6, "success"), ("EURUSD", 7, "success"),
        ("FAILED", 2, "success"), ("FAILED", 1, "error"),
    ]:
        when = datetime.now().astimezone() - timedelta(days=age)
        database.write_log(dict(series_id=series_id, status=status, started_at=when, finished_at=when))

    def data(code, start, request):
        frequency = "D" if code == "DLY" else "M"
        unit = "USD" if code.startswith("EXR/") else "Index"
        return {"frequency": frequency, "unit": unit, "observations": []}

    monkeypatch.setitem(sync_module.PROVIDERS, "fred", data)
    monkeypatch.setitem(sync_module.PROVIDERS, "ecb", data)
    assert [row["series_id"] for row in fd.sync(due_only=True)] == ["DAILY", "EURUSD", "FAILED"]
    assert fd.sync(due_only=True) == []
    assert all(row["status"] == "success" for row in fd.sync())
    with database.sync_lock(), pytest.raises(RuntimeError, match="sync lock"):
        fd.sync()


def test_incremental_window_handles_delayed_release_and_rejects_future_dates(setup, monkeypatch):
    start = "2024-01-01"
    database.write_observations([
        dict(series_id="CPI", observation_date=start, value=1, fetched_at=datetime(2024, 2, 1, tzinfo=timezone.utc)),
        dict(series_id="CPI", observation_date="2024-02-01", value=None, fetched_at=datetime(2024, 2, 1, tzinfo=timezone.utc)),
    ])
    future = (date.today() + timedelta(days=1)).isoformat()

    def data(code, since, request):
        assert code == "CPI" and since == start
        return {"frequency": "M", "unit": "Index", "observations": [
            {"observation_date": "2023-12-01", "value": -1},
            {"observation_date": start, "value": 2},
            {"observation_date": "2024-02-01", "value": 3},
            {"observation_date": "2024-04-01", "value": 4},
            {"observation_date": future, "value": 99},
        ]}

    monkeypatch.setitem(sync_module.PROVIDERS, "fred", data)
    result = fd.sync("CPI")[0]
    assert (result["rows_new"], result["rows_modified"]) == (1, 2)
    assert fd.get("CPI").tolist() == [2, 3, 4]


def test_metadata_mismatch_and_secret_redaction(setup, monkeypatch):
    monkeypatch.setattr(sync_module, "_request", lambda url: json.dumps({"seriess": [{"id": "CPI", "frequency_short": "D", "units": "Index"}]}).encode() if "/observations?" not in url else json.dumps({"count": 0, "observations": []}).encode())
    result = fd.sync("CPI")
    assert result[0]["status"] == "error"
    assert "frequency or unit" in result[0]["error"]
    monkeypatch.setattr(sync_module, "_request", lambda url: (_ for _ in ()).throw(ValueError("bad test-secret")))
    assert "test-secret" not in str(fd.sync("CPI"))
    assert "test-secret" not in fd.status().to_string()


def test_retry_and_rate_limit(monkeypatch):
    calls, sleeps = [], []
    def fail(url, **kwargs):
        calls.append(url)
        class Response:
            status_code = 429
            headers = {"Retry-After": "120"}
        return Response()
    monkeypatch.setattr(sync_module.requests, "get", fail)
    monkeypatch.setattr(sync_module.time, "sleep", sleeps.append)
    with pytest.raises(RuntimeError, match="more than 60"):
        sync_module._request("https://example.com?api_key=test-secret")
    assert len(calls) == 1


def test_cli_init_status_and_failed_sync(tmp_path):
    import os
    import subprocess
    import sys
    env = dict(os.environ, FINANCIAL_DATA_HOME=str(tmp_path / "cli"))
    command = [sys.executable, "-c", "from financial_data.cli import main; raise SystemExit(main())"]
    init = subprocess.run(command + ["init"], env=env, text=True, capture_output=True)
    assert init.returncode == 0
    status = subprocess.run(command + ["status"], env=env, text=True, capture_output=True)
    assert status.returncode == 0
    for args in (["sync"], ["sync", "--due"]):
        empty = subprocess.run(command + args, env=env, text=True, capture_output=True)
        assert empty.returncode == 0 and json.loads(empty.stdout) == []
    failed = subprocess.run(command + ["sync", "UNKNOWN"], env=env, text=True, capture_output=True)
    assert failed.returncode == 1
    assert '"status": "error"' in failed.stdout


def test_parallel_sync_runs_distinct_providers_concurrently_and_preserves_order(tmp_path, monkeypatch):
    import threading
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    monkeypatch.setenv("FRED_API_KEY", "test-key")
    monkeypatch.setenv("FINANCIAL_DATA_SYNC_WORKERS", "4")
    fd.init()
    fd.register_series("EURUSD", "EUR/USD", "ecb", "EXR/M.USD.EUR.SP00.A", "M", "USD")
    fd.register_series("CPI", "US CPI", "fred", "CPIAUCSL", "M", "Index 1982-1984=100")

    barrier = threading.Barrier(2, timeout=2.0)

    def fake_request(url, *, payload=None):
        if "ecb.europa.eu" in url:
            barrier.wait()
            return ECB_CSV
        if "series/observations" in url:
            barrier.wait()
            return json.dumps({"count": 1, "observations": [{"date": "2024-01-01", "value": "310.0"}]}).encode()
        if "fred/series?" in url:
            return json.dumps({"seriess": [{"id": "CPIAUCSL", "frequency_short": "M", "units": "Index 1982-1984=100"}]}).encode()
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(sync_module, "_request", fake_request)
    results = fd.sync(["EURUSD", "CPI"], full=True)
    assert [r["series_id"] for r in results] == ["EURUSD", "CPI"]
    assert all(r["status"] == "success" for r in results)
    assert fd.get("EURUSD").iloc[-1] == pytest.approx(1.20)
    assert fd.get("CPI").iloc[-1] == pytest.approx(310.0)


def test_per_host_throttle_does_not_block_distinct_hosts(monkeypatch):
    sleeps = []
    monkeypatch.setattr(sync_module, "_last_request_by_host", {"host-a.test": 10.0})
    monkeypatch.setattr(sync_module, "_last_request", 0.0)
    monkeypatch.setattr(sync_module.time, "monotonic", lambda: 10.2)
    monkeypatch.setattr(sync_module.time, "sleep", sleeps.append)
    sync_module._throttle("https://host-b.test/data", 2.0)
    sync_module._throttle("https://host-a.test/data", 2.0)
    assert sleeps[0] == 0
    assert sleeps[1] == pytest.approx(1.8)


def test_invalid_sync_workers_raises(monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_SYNC_WORKERS", "99")
    with pytest.raises(ValueError, match="FINANCIAL_DATA_SYNC_WORKERS"):
        sync_module._sync_workers()


def test_request_retries_transient_5xx_and_fails_fast_on_404(monkeypatch):
    sleeps = []
    codes = iter([500, 502, 504, 200])

    def fake_get(url, **kwargs):
        status = next(codes)
        class Response:
            status_code = status
            headers = {}
            content = b"ok"
        return Response()

    monkeypatch.setattr(sync_module.requests, "get", fake_get)
    monkeypatch.setattr(sync_module.time, "sleep", sleeps.append)
    monkeypatch.setattr(sync_module, "_throttle", lambda url, interval: None)
    assert sync_module._request("https://example.com/transient") == b"ok"
    assert sleeps == [2, 4, 8]

    calls_404 = []
    def fake_404(url, **kwargs):
        calls_404.append(url)
        class Response:
            status_code = 404
            headers = {}
            content = b"missing"
        return Response()

    monkeypatch.setattr(sync_module.requests, "get", fake_404)
    with pytest.raises(RuntimeError, match="Provider HTTP error 404"):
        sync_module._request("https://example.com/missing")
    assert len(calls_404) == 1


def test_sync_raises_clean_runtime_error_on_duckdb_lock_conflict(setup, monkeypatch):
    monkeypatch.setattr(
        sync_module,
        "_request",
        lambda url: ECB_CSV,
    )
    def raise_lock(*args, **kwargs):
        raise duckdb.IOException('IO Error: Could not set lock on file "x.duckdb": Conflicting lock is held')
    monkeypatch.setattr(database, "write_sync", raise_lock)
    monkeypatch.setattr(database, "write_log", raise_lock)
    with pytest.raises(RuntimeError, match="Conflicting lock"):
        fd.sync("EURUSD")


def test_world_bank_shares_indicator_metadata_requests_within_sync(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    fd.init()
    calls = []

    def fake_request(url):
        calls.append(url)
        if "/country/" not in url:
            return json.dumps([
                {"page": 1, "pages": 1, "total": 1},
                [{"id": "NY.GDP.MKTP.CD", "name": "GDP", "unit": "", "source": {"id": "2", "value": "WDI"}}],
            ]).encode()
        iso = url.split("/country/")[1].split("/")[0]
        return json.dumps([
            {"page": 1, "pages": 1, "total": 1, "sourceid": "2"},
            [{"countryiso3code": iso, "indicator": {"id": "NY.GDP.MKTP.CD"}, "date": "2024", "value": 100.0}],
        ]).encode()

    monkeypatch.setattr(sync_module, "_request", fake_request)
    fd.register_world_bank_series("WB_FRA_GDP", "France GDP", "FRA/NY.GDP.MKTP.CD", "USD")
    fd.register_world_bank_series("WB_USA_GDP", "USA GDP", "USA/NY.GDP.MKTP.CD", "USD")
    calls.clear()

    results = fd.sync(["WB_FRA_GDP", "WB_USA_GDP"], full=True)
    assert all(r["status"] == "success" for r in results)
    meta_calls = [u for u in calls if "/country/" not in u]
    assert len(meta_calls) == 1

