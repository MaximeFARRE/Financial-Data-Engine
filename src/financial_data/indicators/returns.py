"""Returns from price, index or portfolio levels."""

import math

import pandas as pd

from .trend import _positive, _values


def _simple_returns(values: pd.Series) -> pd.Series:
    return values / values.shift().replace(0, float("nan")) - 1


def log_return(series: str | pd.Series, periods: int = 1) -> pd.Series:
    """Continuously compounded return, as a decimal.

    Formula: log_return[t] = ln(x[t]) - ln(x[t-periods]).
    periods is a positive integer row lag. Both endpoints must be strictly
    positive. A missing or nonpositive endpoint yields a missing result.
    """
    _positive(periods, "periods")
    values = _values(series)
    logs = values.where(values > 0).map(math.log, na_action="ignore")
    return logs.diff(periods).rename(f"{values.name}_log_return_{periods}")


def cumulative_return(series: str | pd.Series) -> pd.Series:
    """Cumulative simple return since the first positive level, as a decimal.

    Formula: cumulative_return[t] = x[t] / base - 1, where base is the
    first strictly positive level. Results before base are missing. After
    base, zero represents a 100% loss and missing or negative levels yield
    missing results. Intermediate gaps do not change the base.
    """
    values = _values(series)
    positive = values[values > 0]
    result = pd.Series(float("nan"), index=values.index)
    if not positive.empty:
        start = positive.index[0]
        levels = values.loc[start:]
        result.loc[start:] = levels.where(levels >= 0) / positive.iloc[0] - 1
    return result.rename(f"{values.name}_cumulative_return")
