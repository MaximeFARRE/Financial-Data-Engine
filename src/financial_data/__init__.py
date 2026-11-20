"""Local financial data storage and read-only access."""

from .api import get, get_prices, metadata, search
from .database import init, migrate
from .indicators.risk import drawdown, volatility
from .indicators.trend import momentum, sma, spread, zscore
from .sync import register_cboe_series, register_dbnomics_series, register_price_series, register_series, register_stooq_series, status, sync, sync_vintage

__version__ = "0.0.1"
__all__ = ["init", "migrate", "get", "get_prices", "metadata", "search", "register_series",
           "register_price_series", "register_dbnomics_series", "register_cboe_series", "register_stooq_series", "status", "sync", "sync_vintage", "sma", "momentum", "volatility", "spread", "drawdown", "zscore"]
