import json
import math

import pandas as pd
import pytest

import financial_data as fd


def test_indicators_on_caller_supplied_series(tmp_path, monkeypatch):
    home = tmp_path / "unused"
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(home))
    index = pd.to_datetime(["2024-01-02", "2024-01-04", "2024-01-05", "2024-01-08"])
    values = pd.Series([100, 110, 105, 120], index=index, name="levels", dtype="Int64")
    right = pd.Series([90, 115], index=index[1:3], name="benchmark", dtype="uint64")

    assert fd.sma(values, 2).iloc[1] == 105
    assert fd.ema(values, 2).iloc[1] == pytest.approx(100 / 3 + 220 / 3)
    assert fd.momentum(values, 2).iloc[2] == pytest.approx(.05)
    expected_volatility = abs(.1 - (105 / 110 - 1)) / math.sqrt(2) * math.sqrt(12)
    assert fd.volatility(values, 2, annualization=12).iloc[2] == pytest.approx(expected_volatility)
    expected_spread = pd.Series([math.nan, 20, -10, math.nan], index=index, name="levels_minus_benchmark")
    pd.testing.assert_series_equal(fd.spread(values, right), expected_spread)
    assert fd.drawdown(values).iloc[2] == pytest.approx(105 / 110 - 1)
    assert fd.zscore(values, 2).iloc[1] == pytest.approx(1 / math.sqrt(2))
    assert not home.exists()


def test_ema_preserves_gaps_and_uses_only_prior_observations():
    values = pd.Series([pd.NA, 10, pd.NA, 16, pd.NA, 22, 100], dtype="Float64", name="levels")
    expected = pd.Series([math.nan, math.nan, math.nan, 14, math.nan, 58 / 3], name="levels_ema_2")
    pd.testing.assert_series_equal(fd.ema(values, 2).iloc[:6], expected)
    pd.testing.assert_series_equal(fd.ema(values.iloc[:6], 2), expected)
    with pytest.raises(ValueError, match="positive integer"):
        fd.ema(values, 0)


@pytest.mark.parametrize("index", [[2, 1], [1, 1]])
def test_indicators_reject_ambiguous_index(index):
    with pytest.raises(ValueError, match="increasing and unique"):
        fd.sma(pd.Series([1, 2], index=index), 2)


def test_reference_uses_public_function_documentation():
    entries = json.loads(json.dumps(fd.indicator_help()))
    assert set(entries) == {
        "sma", "ema", "momentum", "volatility", "spread", "drawdown", "zscore",
        "wma", "rsi", "macd", "bollinger_bands", "log_return", "cumulative_return",
        "correlation", "beta", "tracking_error", "sharpe_ratio", "sortino_ratio",
        "compound_overnight_index",
    }
    for name, entry in entries.items():
        assert fd.indicator_help(name) == entry
        assert "Formula:" in entry["documentation"]
        assert entry["documentation"].startswith(getattr(fd, name).__doc__.splitlines()[0])
        assert name in fd.__all__
    assert "= 252" in entries["volatility"]["signature"]
    with pytest.raises(KeyError, match="Unknown indicator"):
        fd.indicator_help("unknown")


def test_weighted_average_bollinger_and_macd():
    levels = pd.Series([1.0, 2.0, 3.0, 4.0, math.nan, 8.0], name="price")
    weighted = fd.wma(levels, 2)
    assert weighted.iloc[2] == pytest.approx(8 / 3)
    assert weighted.iloc[[0, 4, 5]].isna().all()

    bands = fd.bollinger_bands(levels, window=2)
    assert list(bands.columns) == ["lower", "middle", "upper"]
    assert list(bands.iloc[2]) == [1.5, 2.5, 3.5]
    assert bands.iloc[[0, 4, 5]].isna().all().all()

    macd = fd.macd(levels, fast=1, slow=3, signal=2)
    assert list(macd.columns) == ["macd", "signal", "histogram"]
    assert math.isnan(macd.loc[2, "signal"])
    assert list(macd.iloc[3]) == pytest.approx([.875, 5 / 6, 1 / 24])
    assert macd.iloc[4].isna().all()
    pd.testing.assert_frame_equal(macd.iloc[:4], fd.macd(levels.iloc[:4], 1, 3, 2))
    with pytest.raises(ValueError, match="fast must be less"):
        fd.macd(levels, fast=3, slow=3)


def test_wilder_rsi_seed_flat_series_and_gaps():
    levels = pd.Series([10.0, 12.0, 11.0, 14.0, math.nan, 90.0, 88.0])
    rsi = fd.rsi(levels, window=2)
    assert rsi.iloc[[0, 1, 4, 5]].isna().all()
    assert list(rsi.iloc[[2, 3, 6]]) == pytest.approx([200 / 3, 800 / 9, 800 / 17])
    assert fd.rsi(pd.Series([2, 2, 2]), 2).iloc[-1] == 50
    assert fd.rsi(pd.Series([1, 2, 3]), 2).iloc[-1] == 100
    assert fd.rsi(pd.Series([3, 2, 1]), 2).iloc[-1] == 0


def test_cumulative_and_log_returns_on_missing_and_nonpositive_levels():
    levels = pd.Series([math.nan, 0, 100, 110, math.nan, 121, -5, 0], name="portfolio")
    cumulative = fd.cumulative_return(levels)
    assert cumulative.iloc[[0, 1, 4, 6]].isna().all()
    assert list(cumulative.iloc[[2, 3, 5, 7]]) == pytest.approx([0, .10, .21, -1])
    logs = fd.log_return(levels)
    assert logs.iloc[[0, 1, 2, 4, 5, 6, 7]].isna().all()
    assert logs.iloc[3] == pytest.approx(math.log(1.10))
    assert fd.log_return(levels, 2).iloc[5] == pytest.approx(math.log(1.10))
    assert fd.cumulative_return(levels.iloc[:2]).isna().all()


def test_benchmark_metrics_use_returns_over_the_same_intervals():
    levels = pd.Series([100, 120, 108, 151.2], name="asset")
    benchmark = pd.Series([100, 110, 104.5, 125.4], name="benchmark")
    assert fd.beta(levels, benchmark, 2).iloc[2] == pytest.approx(2)
    assert fd.correlation(levels, benchmark, 2).iloc[2] == pytest.approx(1)
    error = fd.tracking_error(levels, benchmark, 2, annualization=12)
    assert error.iloc[2] == pytest.approx(.15 / math.sqrt(2) * math.sqrt(12))
    for measure in (fd.beta, fd.correlation, fd.tracking_error):
        result = measure(levels, benchmark.drop(1), 2)
        assert result.index.equals(levels.index)
        assert result.isna().all()
    flat = pd.Series([100] * 4, name="flat")
    assert fd.beta(levels, flat, 2).isna().all()
    assert fd.correlation(levels, flat, 2).isna().all()
    assert fd.tracking_error(levels, levels, 2).iloc[-1] == 0


def test_sharpe_and_sortino_rates_and_undefined_denominators():
    levels = pd.Series([100, 120, 108], name="asset")
    sharpe = fd.sharpe_ratio(levels, 2, risk_free=.01, annualization=12)
    sortino = fd.sortino_ratio(levels, 2, target=.01, annualization=12)
    assert sharpe.iloc[2] == pytest.approx(.04 / (.30 / math.sqrt(2)) * math.sqrt(12))
    assert sortino.iloc[2] == pytest.approx(.04 / (.11 / math.sqrt(2)) * math.sqrt(12))
    assert sharpe.iloc[:2].isna().all() and sortino.iloc[:2].isna().all()
    assert fd.sharpe_ratio(pd.Series([100] * 3), 2).isna().all()
    assert fd.sortino_ratio(pd.Series([100, 110, 115]), 2).isna().all()
    with pytest.raises(ValueError, match="rate must be finite"):
        fd.sharpe_ratio(levels, 2, risk_free=math.nan)
