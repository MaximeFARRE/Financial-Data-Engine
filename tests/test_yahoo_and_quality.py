"""Offline tests for Yahoo Finance prices/corporate actions, quality checks and health()."""

import importlib
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

import financial_data as fd
from financial_data import database, validate

sync_module = importlib.import_module("financial_data.sync")


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    fd.init()


def _yahoo_payload(
    *,
    symbol="AAPL",
    currency="USD",
    instrument_type="EQUITY",
    tz="America/New_York",
    timestamps=None,
    opens=None,
    highs=None,
    lows=None,
    closes=None,
    volumes=None,
    adjclose=None,
    dividends=None,
    splits=None,
    regular_end=None,
):
    timestamps = timestamps or [1704205800, 1704292200]  # 2024-01-02, 2024-01-03 14:30 UTC (09:30 NY)
    opens = opens if opens is not None else [100.0, 102.0]
    highs = highs if highs is not None else [105.0, 106.0]
    lows = lows if lows is not None else [99.0, 101.0]
    closes = closes if closes is not None else [104.0, 105.0]
    volumes = volumes if volumes is not None else [1000.0, 1200.0]
    adjclose = adjclose if adjclose is not None else [102.0, 103.0]
    meta = {
        "symbol": symbol,
        "longName": f"{symbol} Inc.",
        "currency": currency,
        "instrumentType": instrument_type,
        "exchangeName": "NMS",
        "exchangeTimezoneName": tz,
    }
    if regular_end is not None:
        meta["currentTradingPeriod"] = {"regular": {"end": regular_end}}
    return json.dumps({
        "chart": {
            "result": [{
                "meta": meta,
                "timestamp": timestamps,
                "indicators": {
                    "quote": [{"open": opens, "high": highs, "low": lows, "close": closes, "volume": volumes}],
                    "adjclose": [{"adjclose": adjclose}],
                },
                "events": {
                    "dividends": dividends or {},
                    "splits": splits or {},
                },
            }],
            "error": None,
        }
    }).encode("utf-8")


def test_yahoo_empty_full_history_is_an_error_but_incremental_can_be_empty():
    from financial_data.providers import yahoo
    payload = _yahoo_payload(closes=[None, None])
    with pytest.raises(ValueError, match='no historical prices'):
        yahoo.fetch('AAPL', None, lambda url: payload)
    assert yahoo.fetch('AAPL', '2024-01-01', lambda url: payload)['prices'] == []


def test_yahoo_register_sync_corporate_actions_and_idempotence(db, monkeypatch):
    payload = _yahoo_payload(
        dividends={"1704205800": {"date": 1704205800, "amount": 0.25}},
        splits={"1704292200": {"date": 1704292200, "numerator": 2.0, "denominator": 1.0}},
    )
    monkeypatch.setattr(sync_module, "_request", lambda url: payload)

    fd.register_yahoo_series("AAPL_Y", "AAPL")
    meta = fd.metadata("AAPL_Y")
    assert meta["provider"] == "yahoo"
    assert meta["adjustment"] == "split-adjusted"
    assert meta["currency"] == "USD"

    first = fd.sync("AAPL_Y", full=True)[0]
    assert first["status"] == "success"
    assert first["rows_new"] == 2

    prices = fd.get_prices("AAPL_Y")
    assert list(prices.columns) == ["open", "high", "low", "close", "volume", "adjusted_close"]
    assert prices["close"].tolist() == [104.0, 105.0]
    assert prices["adjusted_close"].tolist() == [102.0, 103.0]

    actions = fd.get_corporate_actions("AAPL_Y")
    assert len(actions) == 2
    assert actions["action_type"].tolist() == ["dividend", "split"]
    assert actions.iloc[0]["amount"] == 0.25
    assert actions.iloc[1]["ratio"] == 2.0

    # Repeat sync is idempotent for both prices and corporate_actions
    repeat = fd.sync("AAPL_Y", full=True)[0]
    assert repeat["rows_new"] == 0
    assert repeat["rows_ignored"] == 2
    assert len(fd.get_corporate_actions("AAPL_Y")) == 2


def test_yahoo_excludes_intraday_bar_and_zero_ohl_placeholders(db, monkeypatch):
    future_end = int((datetime.now(timezone.utc) + timedelta(hours=2)).timestamp())
    payload = _yahoo_payload(
        symbol="LQQ.PA",
        currency="EUR",
        instrument_type="ETF",
        tz="Europe/Paris",
        timestamps=[1704186000, future_end - 3600],
        opens=[0.0, 50.0],
        highs=[0.0, 52.0],
        lows=[0.0, 49.0],
        closes=[48.0, 51.0],
        volumes=[100.0, 200.0],
        adjclose=[48.0, 51.0],
        regular_end=future_end,
    )
    monkeypatch.setattr(sync_module, "_request", lambda url: payload)
    fd.register_yahoo_series("LQQ_Y", "LQQ.PA")
    res = fd.sync("LQQ_Y", full=True)[0]
    assert res["rows_new"] == 1
    prices = fd.get_prices("LQQ_Y")
    assert len(prices) == 1
    assert pd.isna(prices.iloc[0]["open"])
    assert prices.iloc[0]["close"] == 48.0


def test_ensure_yahoo_generic_ticker(db, monkeypatch):
    monkeypatch.setattr(sync_module, "_request", lambda url: _yahoo_payload(symbol="IWDA.AS", currency="EUR", instrument_type="ETF"))
    result = fd.ensure("IWDA.AS", provider="yahoo")
    assert result["series_id"] == "YAHOO_IWDA_AS"
    assert result["provider"] == "yahoo"
    assert result["currency"] == "EUR"
    assert result["observations"] == 2


def test_validate_quality_flags_and_split_awareness():
    rows = [
        {"session_date": "2024-01-02", "open": 100.0, "high": 99.0, "low": 98.0, "close": 100.0, "volume": None, "adjusted_close": None, "quality": None},
        {"session_date": "2024-01-20", "open": 100.0, "high": 200.0, "low": 100.0, "close": 200.0, "volume": 10.0, "adjusted_close": None, "quality": None},
        {"session_date": "2024-01-22", "open": 200.0, "high": 500.0, "low": 200.0, "close": 500.0, "volume": 10.0, "adjusted_close": None, "quality": None},
    ]
    with pytest.raises(ValueError, match="Inconsistent OHLC"):
        validate.prices(rows)

    q = validate.prices(
        rows,
        corporate_actions=[{"action_type": "split", "effective_date": "2024-01-20"}],
        strict_ohlc=False,
    )
    assert q["missing_ohlcv_fields"] == 1
    assert q["ohlc_inconsistencies"] == {"count": 1, "sample_dates": ["2024-01-02"]}
    assert q["large_gaps"] == {"count": 1, "sample_ranges": ["2024-01-02..2024-01-20"]}
    # 2024-01-20 is a split date so only 2024-01-22 is flagged as extreme_moves
    assert q["extreme_moves"] == {"count": 1, "sample_dates": ["2024-01-22"]}


def test_health_reports_un_synced_errors_stale_and_cli(db, tmp_path, monkeypatch):
    fd.register_series("NEVER", "Never synced", "fred", "NVR", "D", "Index")
    fd.register_series("OLD_OK", "Old series", "fred", "OLD", "D", "Index")
    fd.register_series("ERR", "Errored", "fred", "ERR", "D", "Index")

    old_time = datetime.now(timezone.utc) - timedelta(days=10)
    database.write_log(dict(series_id="OLD_OK", provider="fred", started_at=old_time, finished_at=old_time,
                             status="success", quality={"missing_values": 2}))
    database.write_log(dict(series_id="ERR", provider="fred", started_at=old_time, finished_at=old_time,
                             status="error", error="Provider HTTP error 503"))

    report = fd.health().set_index("series_id")
    assert report.loc["NEVER", "stale"]
    assert "never_synced" in report.loc["NEVER", "issues"]
    assert report.loc["OLD_OK", "stale"]
    assert "stale" in report.loc["OLD_OK", "issues"]
    assert "missing_values=2" in report.loc["OLD_OK", "issues"]
    assert "sync_error" in report.loc["ERR", "issues"]

    env = {"FINANCIAL_DATA_HOME": str(tmp_path), "PATH": ""}
    cli = subprocess.run([sys.executable, "-m", "financial_data.cli", "health"], env=env, text=True, capture_output=True)
    # cli.py has no __main__ block, so invoke the console script via python -c
    cli = subprocess.run(
        [sys.executable, "-c", "import sys; from financial_data.cli import main; sys.argv=['financial-data','health']; main()"],
        env=env, text=True, capture_output=True,
    )
    assert cli.returncode == 0
    assert "NEVER" in cli.stdout
    assert "ERR" in cli.stdout


def test_validate_rejects_booleans_in_observations_and_prices():
    with pytest.raises(ValueError, match="Invalid observation value"):
        validate.observations([{"observation_date": "2024-01-02", "value": True}])
    with pytest.raises(ValueError, match="Invalid close"):
        validate.prices([{
            "session_date": "2024-01-02", "open": 10.0, "high": 12.0, "low": 9.0,
            "close": True, "volume": 100.0, "adjusted_close": None, "quality": None,
        }])


def test_health_uses_frequency_aware_staleness_and_handles_manual_series(db):
    from datetime import date
    today = date.today()
    now = datetime.now(timezone.utc)

    # Monthly (70d old), Quarterly (160d old), Annual (700d old) should NOT be falsely stale;
    # Annual (800d old) SHOULD be stale.
    fd.register_series("M_FRESH", "Monthly fresh", "ecb", "M/1", "M", "Index")
    fd.register_series("Q_FRESH", "Quarterly fresh", "ecb", "Q/1", "Q", "Index")
    fd.register_series("A_FRESH", "Annual fresh", "ecb", "A/1", "A", "Index")
    fd.register_series("A_STALE", "Annual stale", "ecb", "A/2", "A", "Index")
    fd.register_manual_series("MAN_SERIES", "Manual fund", frequency="D", unit="index points")

    database.write_observations([
        dict(series_id="M_FRESH", observation_date=(today - timedelta(days=70)).isoformat(), value=1.0, fetched_at=now),
        dict(series_id="Q_FRESH", observation_date=(today - timedelta(days=160)).isoformat(), value=1.0, fetched_at=now),
        dict(series_id="A_FRESH", observation_date=(today - timedelta(days=700)).isoformat(), value=1.0, fetched_at=now),
        dict(series_id="A_STALE", observation_date=(today - timedelta(days=800)).isoformat(), value=1.0, fetched_at=now),
        dict(series_id="MAN_SERIES", observation_date=(today - timedelta(days=20)).isoformat(), value=100.0, fetched_at=now),
    ])
    for sid in ("M_FRESH", "Q_FRESH", "A_FRESH", "A_STALE"):
        database.write_log(dict(series_id=sid, provider="ecb", started_at=now, finished_at=now, status="success"))
    # Legacy remote-sync error log on a manual series should not flag sync_error or stale in health()
    database.write_log(dict(
        series_id="MAN_SERIES", provider="manual", started_at=now, finished_at=now,
        status="error", error="Unsupported provider",
    ))

    report = fd.health().set_index("series_id")
    assert bool(report.loc["M_FRESH", "stale"]) is False
    assert bool(report.loc["Q_FRESH", "stale"]) is False
    assert bool(report.loc["A_FRESH", "stale"]) is False
    assert bool(report.loc["A_STALE", "stale"]) is True
    assert "data_stale" in report.loc["A_STALE", "issues"]
    assert bool(report.loc["MAN_SERIES", "stale"]) is False
    assert "sync_error" not in report.loc["MAN_SERIES", "issues"]
    assert "manual" in report.loc["MAN_SERIES", "issues"]

