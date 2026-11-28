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


def compound_overnight_index(rates: pd.Series, accrual_dates: pd.DatetimeIndex, *, day_basis: int = 360, initial_value: float = 100.0) -> pd.Series:
    """Compound annualized overnight rates across explicit accrual dates.

    Formula: I[next] = I[current] * (1 + rate[current] / 100 * days / day_basis).

    ``rates`` is a Series in percent per annum, indexed by effective dates.
    ``accrual_dates`` is the complete, independently supplied ordered calendar
    of business-date interval boundaries, including the final end date. Rates
    must exist exactly at every boundary except the final one. Each rate earns
    simple interest for the actual calendar days until the next boundary;
    interest is compounded once at that next boundary. No date or rate is
    inferred, carried forward, or interpolated. ``day_basis`` is the annual
    denominator, e.g. 360; rates may be negative if each factor stays positive.

    This is realized accrual, not a point-in-time tradable strategy. The caller
    must verify the source convention, calendar, publication times, revisions,
    and any cutover between benchmarks. It is not suitable for discount yields.
    """
    if not isinstance(rates, pd.Series) or not isinstance(rates.index, pd.DatetimeIndex):
        raise ValueError("rates must be a Series indexed by effective dates")
    if not isinstance(accrual_dates, pd.DatetimeIndex) or len(accrual_dates) < 2:
        raise ValueError("accrual_dates must contain at least two explicit boundaries")
    if rates.index.tz is not None or accrual_dates.tz is not None:
        raise ValueError("use timezone-naive effective dates")
    for index in (rates.index, accrual_dates):
        if index.hasnans or not index.is_unique or not index.is_monotonic_increasing or not (index == index.normalize()).all():
            raise ValueError("dates must be unique, increasing, nonmissing calendar dates")
    if not rates.index.equals(accrual_dates[:-1]):
        raise ValueError("rates must cover exactly all accrual dates except the final boundary")
    if isinstance(day_basis, bool) or not isinstance(day_basis, int) or day_basis <= 0:
        raise ValueError("day_basis must be a positive integer")
    if isinstance(initial_value, bool) or not isinstance(initial_value, (int, float)) or not math.isfinite(initial_value) or initial_value <= 0:
        raise ValueError("initial_value must be finite and positive")
    if rates.map(lambda value: isinstance(value, bool)).any():
        raise ValueError("rates must be numeric and finite")
    try:
        values = pd.to_numeric(rates, errors="raise").astype(float)
    except (ValueError, TypeError):
        raise ValueError("rates must be numeric and finite") from None
    if not values.map(math.isfinite).all():
        raise ValueError("rates must be numeric and finite")
    days = (accrual_dates[1:] - accrual_dates[:-1]).days.to_numpy()
    factors = 1.0 + values.to_numpy() / 100.0 * days / day_basis
    if not all(math.isfinite(factor) and factor > 0 for factor in factors):
        raise ValueError("each accrual factor must be finite and positive")
    result = [float(initial_value)]
    for factor in factors:
        level = result[-1] * factor
        if not math.isfinite(level):
            raise ValueError("compounded index is not finite")
        result.append(level)
    return pd.Series(result, index=accrual_dates, name="compounded_overnight_index")
