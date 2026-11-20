"""Trailing calculations over the observations currently stored locally."""

from ..api import get


def _positive(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive integer")


def sma(series, window):
    """Trailing simple average over `window` observations, with a complete window."""
    _positive(window, "window")
    return get(series).rolling(window, min_periods=window).mean().rename(f"{series}_sma_{window}")


def momentum(series, periods):
    """Simple trailing return over `periods` observations, without filling gaps."""
    _positive(periods, "periods")
    values = get(series)
    denominator = values.shift(periods).replace(0, float("nan"))
    return (values / denominator - 1).rename(f"{series}_momentum_{periods}")


def spread(left, right):
    """Left minus right, aligned on the union of dates and never forward-filled."""
    data = get([left, right])
    return (data[left] - data[right]).rename(f"{left}_minus_{right}")


def zscore(series, window):
    """Trailing deviation from the mean in sample standard deviations."""
    _positive(window, "window")
    if window < 2:
        raise ValueError("window must be at least 2")
    values = get(series)
    rolling = values.rolling(window, min_periods=window)
    deviation = rolling.std(ddof=1).replace(0, float("nan"))
    return ((values - rolling.mean()) / deviation).rename(f"{series}_zscore_{window}")
