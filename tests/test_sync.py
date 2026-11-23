import importlib
import json
from urllib.parse import parse_qs, urlparse

import duckdb
import pytest

import financial_data as fd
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
    assert [x["rows_ignored"] for x in repeat] == [1, 2]
    assert any("observation_start=2023-10-03" in u for u in state["urls"])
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
    failed = subprocess.run(command + ["sync", "UNKNOWN"], env=env, text=True, capture_output=True)
    assert failed.returncode == 1
    assert '"status": "error"' in failed.stdout
