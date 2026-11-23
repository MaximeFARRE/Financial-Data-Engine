"""Trailing calculations over ordered observations."""

import math

import pandas as pd

from ..api import get


def _positive(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive integer")


def _values(series: str | pd.Series) -> pd.Series:
    if isinstance(series, str):
        return get(series)
    if not isinstance(series, pd.Series):
        raise TypeError("Expected a local series identifier or pandas.Series")
    if not series.index.is_unique or not series.index.is_monotonic_increasing:
        raise ValueError("Series index must be increasing and unique")
    if series.dtype.kind not in "iuf":
        raise TypeError("Series values must be real numbers")
    if series.isin([float("inf"), -float("inf")]).any():
        raise ValueError("Series values must be finite or missing")
    return series.astype(float)


def sma(series: str | pd.Series, window: int) -> pd.Series:
    """Simple moving average, in input units.

    Formula: SMA[t] = (x[t] + ... + x[t-window+1]) / window.
    window is a positive integer counting rows, including the current row.
    The result is missing until the window is full, or if it contains a gap.
    """
    _positive(window, "window")
    values = _values(series)
    result = values.rolling(window, min_periods=window).mean()
    return result.rename(f"{values.name}_sma_{window}")


def ema(series: str | pd.Series, window: int) -> pd.Series:
    """Exponential moving average, in input units.

    Formula: EMA[t] = alpha * x[t] + (1 - alpha) * EMA[prev],
    with alpha = 2 / (window + 1) and EMA seeded by the first valid value.
    window is a positive integer span. Results appear after window valid
    observations. A missing row produces a missing result and leaves the
    state unchanged. prev denotes the previous valid observation.
    """
    _positive(window, "window")
    values = _values(series)
    return _ema(values, window).rename(f"{values.name}_ema_{window}")


def _ema(values: pd.Series, window: int) -> pd.Series:
    result = values.ewm(span=window, adjust=False, ignore_na=True, min_periods=window).mean()
    return result.where(values.notna())


def wma(series: str | pd.Series, window: int) -> pd.Series:
    """Linear weighted moving average, in input units.

    Formula: WMA[t] = sum(i * x[t-window+i] for i=1..window) / sum(1..window).
    The most recent row has the largest weight. window is a positive integer.
    Incomplete windows or windows containing missing values yield missing results.
    """
    _positive(window, "window")
    values = _values(series)
    weights = range(1, window + 1)
    weight_sum = window * (window + 1) / 2
    result = values.rolling(window).apply(lambda rows: rows.dot(weights) / weight_sum, raw=True)
    return result.rename(f"{values.name}_wma_{window}")


def macd(
    series: str | pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
) -> pd.DataFrame:
    """Moving Average Convergence Divergence, in input units.

    Formula: macd = EMA(x, fast) - EMA(x, slow), signal = EMA(macd, signal),
    histogram = macd - signal. Returns those three columns in that order.
    All spans are positive integers and fast < slow. Each EMA starts at its
    first valid input and emits a result after its span of valid inputs.
    Missing inputs leave the EMA state unchanged and yield missing results.
    """
    _positive(fast, "fast")
    _positive(slow, "slow")
    _positive(signal, "signal")
    if fast >= slow:
        raise ValueError("fast must be less than slow")
    values = _values(series)
    line = _ema(values, fast) - _ema(values, slow)
    signal_line = _ema(line, signal)
    return pd.DataFrame({"macd": line, "signal": signal_line, "histogram": line - signal_line})


def bollinger_bands(
    series: str | pd.Series, window: int = 20, deviations: float = 2.0
) -> pd.DataFrame:
    """Bollinger Bands in input units, with lower, middle and upper columns.

    Formula: middle = SMA(x, window), lower = middle - deviations * sigma,
    upper = middle + deviations * sigma, with population std sigma (ddof=0)
    calculated over the same window. window is a positive integer and
    deviations is positive and finite. All rows in the window must be valid.
    """
    _positive(window, "window")
    if isinstance(deviations, bool) or not math.isfinite(deviations) or deviations <= 0:
        raise ValueError("deviations must be positive and finite")
    rolling = _values(series).rolling(window)
    middle = rolling.mean()
    width = deviations * rolling.std(ddof=0)
    return pd.DataFrame({"lower": middle - width, "middle": middle, "upper": middle + width})


def rsi(series: str | pd.Series, window: int = 14) -> pd.Series:
    """Wilder's Relative Strength Index, on a scale from 0 to 100.

    Formula: RSI = 100 * G / (G + L), where G and L smooth max(delta, 0)
    and max(-delta, 0), and delta = x[t] - x[t-1]. Seed each smooth with the
    average of the first window valid changes, then use Wilder's recurrence
    smooth[t] = ((window-1) * smooth[prev] + current) / window.
    window is a positive integer. A missing delta yields a missing RSI and
    leaves the state unchanged. RSI is 50 when both smooths are zero.
    """
    _positive(window, "window")
    values = _values(series)
    changes = values.diff()
    moves = pd.DataFrame({"gain": changes.clip(lower=0), "loss": (-changes).clip(lower=0)})
    seed = moves.dropna().head(window)
    name = f"{values.name}_rsi_{window}"
    if len(seed) < window:
        return pd.Series(float("nan"), index=values.index, name=name)
    seeded = moves.loc[seed.index[-1]:].copy()
    seeded.iloc[0] = seed.mean()
    averages = seeded.ewm(alpha=1 / window, adjust=False, ignore_na=True).mean()
    total = averages["gain"] + averages["loss"]
    result = 100 * (averages["gain"] / total)
    return result.mask(total.eq(0), 50).reindex(values.index).where(changes.notna()).rename(name)


def momentum(series: str | pd.Series, periods: int) -> pd.Series:
    """Trailing simple return as a decimal (0.10 means 10%).

    Formula: momentum[t] = x[t] / x[t-periods] - 1.
    periods is a positive integer row lag. Only the two endpoints are used.
    The result is missing if either endpoint is missing or the lagged value is zero.
    """
    _positive(periods, "periods")
    values = _values(series)
    denominator = values.shift(periods).replace(0, float("nan"))
    return (values / denominator - 1).rename(f"{values.name}_momentum_{periods}")


def spread(left: str | pd.Series, right: str | pd.Series) -> pd.Series:
    """Difference between two series with comparable units and currencies.

    Formula: spread[t] = left[t] - right[t].
    The output uses the sorted union of index labels, with missing values
    wherever either input is missing. The caller ensures unit and currency
    compatibility. Rates entered in percent yield percentage points.
    """
    left_values = _values(left)
    right_values = _values(right)
    result = (left_values - right_values).sort_index()
    return result.rename(f"{left_values.name}_minus_{right_values.name}")


def zscore(series: str | pd.Series, window: int) -> pd.Series:
    """Trailing z-score, a unitless number of sample standard deviations.

    Formula: z[t] = (x[t] - mean(W)) / sample_std(W),
    where W is the trailing window ending at t and sample_std uses window-1.
    window is an integer of at least 2. An incomplete window, a gap or a zero
    standard deviation yields a missing result.
    """
    _positive(window, "window")
    if window < 2:
        raise ValueError("window must be at least 2")
    values = _values(series)
    rolling = values.rolling(window, min_periods=window)
    deviation = rolling.std(ddof=1).replace(0, float("nan"))
    return ((values - rolling.mean()) / deviation).rename(f"{values.name}_zscore_{window}")
