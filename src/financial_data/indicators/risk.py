"""Trailing risk calculations with explicit annualization."""

import math

from ..api import get
from .trend import _positive


def volatility(series, window, annualization=252):
    """Sample standard deviation of simple returns over complete windows."""
    _positive(window, "window")
    _positive(annualization, "annualization")
    if window < 2:
        raise ValueError("window must be at least 2 for sample volatility")
    values = get(series)
    returns = values / values.shift(1).replace(0, float("nan")) - 1
    return (returns.rolling(window, min_periods=window).std(ddof=1) * math.sqrt(annualization)).rename(f"{series}_volatility_{window}")


def drawdown(series):
    """Percentage distance from the maximum observed so far for positive levels."""
    values = get(series)
    valid = values.where(values > 0)
    return (valid / valid.cummax() - 1).rename(f"{series}_drawdown")
