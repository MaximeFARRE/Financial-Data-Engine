"""Trailing risk calculations with explicit annualization."""

import math

import pandas as pd

from .returns import _simple_returns
from .trend import _positive, _values


def volatility(series: str | pd.Series, window: int, annualization: int = 252) -> pd.Series:
    """Annualized trailing sample volatility of simple returns, as a decimal.

    Formula: r[t] = x[t] / x[t-1] - 1;
    vol[t] = sample_std(r[t-window+1], ..., r[t]) * sqrt(annualization).
    window is an integer of at least 2. The sample variance uses window-1.
    window returns require window+1 consecutive rows with valid endpoints
    and nonzero denominators. Otherwise the result is missing. annualization
    is a positive integer matching the frequency (252 for daily sessions,
    12 for monthly observations, or 1 for an unannualized result).
    """
    _positive(window, "window")
    _positive(annualization, "annualization")
    if window < 2:
        raise ValueError("window must be at least 2 for sample volatility")
    values = _values(series)
    returns = _simple_returns(values)
    deviation = returns.rolling(window, min_periods=window).std(ddof=1)
    return (deviation * math.sqrt(annualization)).rename(f"{values.name}_volatility_{window}")


def drawdown(series: str | pd.Series) -> pd.Series:
    """Distance from the running peak as a decimal (-0.10 means a 10% loss).

    Formula: drawdown[t] = x[t] / max(x[i] for i <= t if x[i] > 0) - 1.
    A missing, zero or negative level yields a missing result and leaves the
    running peak unchanged. The peak uses the history provided to the call.
    """
    values = _values(series)
    valid = values.where(values > 0)
    return (valid / valid.cummax() - 1).rename(f"{values.name}_drawdown")


def _sample_window(window: int) -> None:
    _positive(window, "window")
    if window < 2:
        raise ValueError("window must be at least 2")


def _paired_returns(series: str | pd.Series, benchmark: str | pd.Series) -> tuple[pd.Series, pd.Series]:
    levels, reference = _values(series).align(_values(benchmark), join="outer")
    return _simple_returns(levels), _simple_returns(reference)


def _excess_returns(values: pd.Series, rate: float) -> pd.Series:
    if isinstance(rate, bool) or not math.isfinite(rate):
        raise ValueError("rate must be finite")
    return _simple_returns(values) - rate


def correlation(series: str | pd.Series, benchmark: str | pd.Series, window: int) -> pd.Series:
    """Rolling Pearson correlation of one-row simple returns, from -1 to 1.

    Formula: corr = cov(r, b) / (sample_std(r) * sample_std(b)), where
    r and b are simple returns of the input and benchmark levels. The levels
    are aligned on the sorted union of their indexes before computing returns.
    Use matching frequencies. window is an integer of at least 2. Missing
    returns or zero variance on either side yield a missing result.
    """
    _sample_window(window)
    returns, reference = _paired_returns(series, benchmark)
    result = returns.rolling(window).corr(reference)
    result = result.replace([math.inf, -math.inf], math.nan).clip(lower=-1, upper=1)
    return result.rename(f"{returns.name}_correlation_{reference.name}_{window}")


def beta(series: str | pd.Series, benchmark: str | pd.Series, window: int) -> pd.Series:
    """Rolling sensitivity to benchmark returns, expressed as a unitless beta.

    Formula: beta = sample_cov(r, b) / sample_var(b), where r and b are
    one-row simple returns of the input and benchmark levels. The levels are
    aligned on the sorted union of indexes before computing returns. Use
    matching frequencies. window is an integer of at least 2. Missing returns
    or zero benchmark variance yield a missing result.
    """
    _sample_window(window)
    returns, reference = _paired_returns(series, benchmark)
    covariance = returns.rolling(window).cov(reference, ddof=1)
    variance = reference.rolling(window).var(ddof=1).replace(0, float("nan"))
    return (covariance / variance).rename(f"{returns.name}_beta_{reference.name}_{window}")


def tracking_error(
    series: str | pd.Series, benchmark: str | pd.Series, window: int, annualization: int = 252
) -> pd.Series:
    """Realized annualized tracking error versus a benchmark, as a decimal.

    Formula: tracking_error = sample_std(r - b) * sqrt(annualization), where
    r and b are one-row simple returns. The levels are aligned on the sorted
    union of indexes before computing returns. All return pairs in the trailing
    window must be valid. window is an integer of at least 2. annualization is
    the positive integer periods per year (or 1 for a per-period result).
    """
    _sample_window(window)
    _positive(annualization, "annualization")
    returns, reference = _paired_returns(series, benchmark)
    deviation = (returns - reference).rolling(window).std(ddof=1)
    return (deviation * math.sqrt(annualization)).rename(
        f"{returns.name}_tracking_error_{reference.name}_{window}"
    )


def sharpe_ratio(
    series: str | pd.Series, window: int, risk_free: float = 0.0, annualization: int = 252
) -> pd.Series:
    """Annualized rolling Sharpe ratio, as a unitless number.

    Formula: Sharpe = mean(r - risk_free) / sample_std(r - risk_free)
    * sqrt(annualization), for one-row simple returns r. risk_free is a
    constant decimal rate per input period. window >= 2 complete return
    rows are required. A zero denominator yields a missing result.
    annualization is the positive integer periods per year (or 1 to disable).
    """
    _sample_window(window)
    _positive(annualization, "annualization")
    values = _values(series)
    rolling = _excess_returns(values, risk_free).rolling(window)
    deviation = rolling.std(ddof=1).replace(0, float("nan"))
    result = rolling.mean() / deviation * math.sqrt(annualization)
    return result.rename(f"{values.name}_sharpe_ratio_{window}")


def sortino_ratio(
    series: str | pd.Series, window: int, target: float = 0.0, annualization: int = 252
) -> pd.Series:
    """Annualized rolling Sortino ratio, as a unitless number.

    Formula: Sortino = mean(r - target) / sqrt(mean(min(r - target, 0)^2))
    * sqrt(annualization), for one-row simple returns r. The downside mean
    includes every row in the trailing window. target is a constant decimal
    rate per input period. window >= 2 complete return rows are required.
    A zero denominator yields a missing result. annualization is the positive
    integer periods per year (or 1 to disable).
    """
    _sample_window(window)
    _positive(annualization, "annualization")
    values = _values(series)
    excess = _excess_returns(values, target)
    downside_squared = excess.clip(upper=0).pow(2)
    deviation = downside_squared.rolling(window).mean().pow(0.5).replace(0, float("nan"))
    result = excess.rolling(window).mean() / deviation * math.sqrt(annualization)
    return result.rename(f"{values.name}_sortino_ratio_{window}")
