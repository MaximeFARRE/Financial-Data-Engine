"""On-demand calculations and their public reference."""

from inspect import getdoc, signature

from .returns import compound_overnight_index, cumulative_return, log_return
from .risk import beta, correlation, drawdown, sharpe_ratio, sortino_ratio, tracking_error, volatility
from .trend import bollinger_bands, ema, macd, momentum, rsi, sma, spread, wma, zscore

_INDICATORS = {
    function.__name__: function
    for function in (
        sma, ema, momentum, volatility, spread, drawdown, zscore,
        wma, rsi, macd, bollinger_bands, log_return, cumulative_return,
        correlation, beta, tracking_error, sharpe_ratio, sortino_ratio, compound_overnight_index,
    )
}


def indicator_help(name: str | None = None) -> dict:
    """Return an indicator's signature and documentation as a serializable dict.

    Omit name to get all entries keyed by public function name. Unknown names
    raise KeyError. This reference needs no data access.
    """
    if name is not None and name not in _INDICATORS:
        raise KeyError(f"Unknown indicator: {name}. Choose from {', '.join(_INDICATORS)}")

    entries = {
        key: {"name": key, "signature": str(signature(function)), "documentation": getdoc(function)}
        for key, function in _INDICATORS.items()
        if name is None or key == name
    }
    return entries if name is None else entries[name]
