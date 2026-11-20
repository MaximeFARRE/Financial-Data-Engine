import importlib
import json
import math

import pandas as pd
import pytest

import financial_data as fd
from financial_data.database import write_prices
from financial_data.providers import dbnomics

sync_module = importlib.import_module("financial_data.sync")


def payload(values=None, attributes=None):
    return {"series": {"num_found": 1, "docs": [{
        "provider_code": "IMF", "dataset_code": "CPI", "series_code": "M.US.PCPI_IX",
        "@frequency": "monthly", "dimensions": {"FREQ": "M", "REF_AREA": "US"},
        "observations_attributes": attributes if attributes is not None else [["REFERENCE_PERIOD", "2010A"]],
        "period": ["2024-01", "2024-03"], "period_start_day": ["2024-01-01", "2024-03-01"],
        "value": values if values is not None else [100, "NA"],
    }]}}


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path / "data"))
    fd.init()


def test_dbnomics_sync_revision_and_definition_guard(db, monkeypatch):
    state = payload()
    monkeypatch.setattr(sync_module, "_request", lambda _: json.dumps(state).encode())
    fd.register_dbnomics_series("US_CPI_IMF", "CPI", "IMF/CPI/M.US.PCPI_IX", "index 2010=100")
    assert fd.metadata("US_CPI_IMF")["metadata"]["source_definition"]["dimensions"]["REF_AREA"] == "US"
    first = fd.sync("US_CPI_IMF")[0]
    assert first["rows_new"] == 2 and first["quality"]["missing_values"] == 1
    assert fd.sync("US_CPI_IMF")[0]["rows_ignored"] == 2
    assert list(fd.get("US_CPI_IMF").index.month) == [1, 3]
    state["series"]["docs"][0]["value"][0] = 101
    assert fd.sync("US_CPI_IMF", full=True)[0]["rows_modified"] == 1
    state["series"]["docs"][0]["observations_attributes"] = [["REFERENCE_PERIOD", "2020A"]]
    state["series"]["docs"][0]["value"][0] = 200
    result = fd.sync("US_CPI_IMF", full=True)[0]
    assert result["status"] == "error" and "definition changed" in result["error"]
    assert fd.get("US_CPI_IMF").iloc[0] == 101
    with pytest.raises(ValueError, match="No verified"):
        fd.get("US_CPI_IMF", as_of="2024-03-01")


def test_dbnomics_bad_source_and_periods():
    def fetch(data):
        return dbnomics.fetch("IMF/CPI/M.US.PCPI_IX", None, lambda _: json.dumps(data).encode())
    bad = payload()
    bad["series"]["docs"][0]["period_start_day"][0] = "2024-01-02"
    with pytest.raises(ValueError, match="disagree"):
        fetch(bad)
    bad = payload()
    bad["series"]["docs"][0]["value"].pop()
    with pytest.raises(ValueError, match="length"):
        fetch(bad)
    with pytest.raises(ValueError):
        dbnomics.fetch("IMF/CPI/../x", None, lambda _: b"")


def test_rolling_zscore_drawdown_and_future(db):
    fd.register_price_series("A", "A", "A", "USD")
    def row(day, value):
        return dict(series_id="A", session_date=day, close=value, fetched_at="2024-01-10T00:00:00Z")
    write_prices([row("2024-01-01", 10), row("2024-01-02", 12), row("2024-01-03", 9)])
    before = fd.drawdown("A")
    assert before.iloc[2] == pytest.approx(-.25)
    assert fd.zscore("A", 2).iloc[2] == pytest.approx(-1 / math.sqrt(2))
    write_prices([row("2024-01-04", 99)])
    pd.testing.assert_series_equal(before, fd.drawdown("A").iloc[:3])
    with pytest.raises(ValueError):
        fd.zscore("A", 1)
