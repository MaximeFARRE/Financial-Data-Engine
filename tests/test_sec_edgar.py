"""Offline tests for SEC EDGAR XBRL company concept fundamentals."""

import json
import sys

import pytest

import financial_data as fd
from financial_data import database

sync_mod = sys.modules["financial_data.sync"]


def test_sec_edgar_duration_instant_restatement_and_shared_http(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    fd.init()

    tickers_payload = {
        "0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."},
    }
    net_income_payload = {
        "cik": 320193,
        "taxonomy": "us-gaap",
        "tag": "NetIncomeLoss",
        "label": "Net Income (Loss)",
        "entityName": "Apple Inc.",
        "units": {
            "USD": [
                # Initial FY2025 10-K
                {"start": "2024-09-29", "end": "2025-09-27", "val": 100_000, "accn": "0000320193-25-000010", "fy": 2025, "fp": "FY", "form": "10-K", "filed": "2025-11-01"},
                # Restated FY2025 in 10-K/A (later filed date -> must win)
                {"start": "2024-09-29", "end": "2025-09-27", "val": 102_000, "accn": "0000320193-26-000002", "fy": 2025, "fp": "FY", "form": "10-K/A", "filed": "2026-02-10"},
                # 8-K must be ignored
                {"start": "2024-09-29", "end": "2025-09-27", "val": 999_999, "accn": "0000320193-26-000099", "fy": 2025, "fp": "FY", "form": "8-K", "filed": "2026-05-01"},
                # FY2026 10-K
                {"start": "2025-09-28", "end": "2026-09-26", "val": 130_000, "accn": "0000320193-26-000026", "fy": 2026, "fp": "FY", "form": "10-K", "filed": "2026-11-03"},
                # True single quarter Q3 2026 (~91 days -> must be kept for quarterly)
                {"start": "2026-03-29", "end": "2026-06-27", "val": 31_000, "accn": "0000320193-26-000020", "fy": 2026, "fp": "Q3", "form": "10-Q", "filed": "2026-08-01"},
                # 9-month YTD Q3 2026 (~272 days -> must be EXCLUDED from both annual and quarterly!)
                {"start": "2025-09-28", "end": "2026-06-27", "val": 95_000, "accn": "0000320193-26-000020", "fy": 2026, "fp": "Q3", "form": "10-Q", "filed": "2026-08-01"},
            ]
        },
    }
    assets_payload = {
        "cik": 320193,
        "taxonomy": "us-gaap",
        "tag": "Assets",
        "label": "Assets",
        "entityName": "Apple Inc.",
        "units": {
            "USD": [
                {"end": "2026-06-27", "val": 390_000, "accn": "0000320193-26-000020", "fy": 2026, "fp": "Q3", "form": "10-Q", "filed": "2026-08-01"},
                {"end": "2026-09-26", "val": 405_000, "accn": "0000320193-26-000026", "fy": 2026, "fp": "FY", "form": "10-K", "filed": "2026-11-03"},
            ]
        },
    }

    calls = []

    def fake_request(url):
        calls.append(url)
        if url.endswith("company_tickers.json"):
            return json.dumps(tickers_payload).encode("utf-8")
        if "NetIncomeLoss.json" in url:
            return json.dumps(net_income_payload).encode("utf-8")
        if "Assets.json" in url:
            return json.dumps(assets_payload).encode("utf-8")
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(sync_mod, "_request", fake_request)

    fd.register_sec_edgar("SEC_AAPL_NI_A", "AAPL", "NetIncomeLoss", period="annual")
    fd.register_sec_edgar("SEC_AAPL_NI_Q", "0000320193", "NetIncomeLoss", period="quarterly")
    fd.register_sec_edgar("SEC_AAPL_ASSETS_Q", "0000320193", "Assets", period="quarterly")

    calls.clear()
    res = fd.sync(["SEC_AAPL_NI_A", "SEC_AAPL_NI_Q", "SEC_AAPL_ASSETS_Q"], full=True)
    assert all(r["status"] == "success" for r in res)
    # Annual and quarterly NetIncomeLoss share 1 HTTP request + 1 for Assets = 2 calls
    assert len(calls) == 2

    ni_a = fd.get("SEC_AAPL_NI_A")
    assert list(ni_a.index.strftime("%Y-%m-%d")) == ["2025-09-27", "2026-09-26"]
    assert ni_a.loc["2025-09-27"] == 102_000.0  # restated 10-K/A wins over 10-K and 8-K
    assert ni_a.loc["2026-09-26"] == 130_000.0

    ni_q = fd.get("SEC_AAPL_NI_Q")
    assert list(ni_q.index.strftime("%Y-%m-%d")) == ["2026-06-27"]
    assert ni_q.loc["2026-06-27"] == 31_000.0  # single quarter only, 9M YTD excluded

    assets_q = fd.get("SEC_AAPL_ASSETS_Q")
    assert list(assets_q.index.strftime("%Y-%m-%d")) == ["2026-06-27", "2026-09-26"]
    assert assets_q.loc["2026-09-26"] == 405_000.0

    # Verify vintage_date stores exact SEC filed date and published_at stays NULL
    with database.connect() as con:
        stored = con.execute(
            "SELECT observation_date, value, status, vintage_date, published_at FROM observations WHERE series_id = 'SEC_AAPL_NI_A' ORDER BY observation_date"
        ).fetchall()
    assert str(stored[0][3]) == "2026-02-10"
    assert stored[0][2] == "10-K/A:FY"
    assert stored[0][4] is None

    # Idempotence on repeat sync
    repeat = fd.sync(["SEC_AAPL_NI_A"], full=True)[0]
    assert repeat["rows_new"] == 0 and repeat["rows_modified"] == 0 and repeat["rows_ignored"] == 2

    # Error cases
    with pytest.raises(LookupError):
        fd.register_sec_edgar("BAD_TICKER", "UNKNOWN999", "NetIncomeLoss")
    with pytest.raises(ValueError):
        fd.register_sec_edgar("BAD_UNIT", "0000320193", "NetIncomeLoss", unit="EUR")
