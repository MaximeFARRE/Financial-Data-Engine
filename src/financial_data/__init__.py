"""Local financial data storage and read-only access."""

from .api import eur_overnight_index, get, get_corporate_actions, get_prices, health, metadata, search, search_catalog
from .database import init, migrate, set_series_discontinued
from .indicators import (
    beta, bollinger_bands, compound_overnight_index, correlation, cumulative_return, drawdown, ema,
    indicator_help, log_return, macd, momentum, rsi, sharpe_ratio, sma,
    sortino_ratio, spread, tracking_error, volatility, wma, zscore,
)
from .register import (
    import_manual_csv, register_aqr_factor, register_betashares_fund, register_boe_series, register_bundesbank_series,
    register_catalog, register_cboe_put_call, register_cboe_series,
    register_cftc_cot, register_cleveland_fed_series, register_damodaran_series,
    register_dbnomics_series, register_eia_series, register_euronext_index,
    register_eurostat_series, register_fear_greed, register_frankfurter_ecb_rate,
    register_fred_public, register_french_series, register_gpr_series, register_insee_series,
    register_japan_jgb, register_manual_series, register_msci_index, register_ny_fed_acm, register_ny_fed_gscpi, register_ny_fed_rate, register_price_series,
    register_sec_edgar, register_series, register_shiller_series, register_sp500_total_return, register_ssga_nav,
    register_stooq_series, register_stoxx_index, register_treasury_debt_series,
    register_treasury_yield, register_world_bank_series, register_yahoo_series,
)
from .sync import (
    backfill_cboe_put_call, ensure, insee_dimensions, search_dbnomics,
    search_ecb, search_fred, status, sync, sync_vintage,
)

__version__ = "0.1.0"
__all__ = [
    "eur_overnight_index", "ensure", "init", "migrate", "get", "get_prices", "get_corporate_actions", "health",
    "metadata", "search", "search_catalog", "search_dbnomics", "search_ecb",
    "search_fred", "insee_dimensions", "register_catalog", "register_eia_series",
    "register_insee_series", "register_series", "register_price_series",
    "register_stoxx_index", "register_sp500_total_return", "register_msci_index",
    "register_euronext_index", "register_fred_public", "register_dbnomics_series",
    "register_betashares_fund", "register_cboe_series", "register_cboe_put_call", "register_fear_greed",
    "register_cftc_cot", "register_damodaran_series", "register_cleveland_fed_series", "register_sec_edgar",
    "register_bundesbank_series", "register_boe_series", "register_aqr_factor",
    "register_shiller_series", "register_gpr_series", "register_ny_fed_gscpi",
    "register_ny_fed_acm", "register_japan_jgb",
    "register_manual_series", "import_manual_csv",
    "backfill_cboe_put_call", "register_ssga_nav", "register_stooq_series",
    "register_eurostat_series", "register_frankfurter_ecb_rate",
    "register_french_series", "register_ny_fed_rate", "register_world_bank_series",
    "register_treasury_debt_series", "register_treasury_yield",
    "register_yahoo_series", "set_series_discontinued", "status", "sync", "sync_vintage",
    "sma", "ema", "momentum", "volatility", "spread", "drawdown", "zscore",
    "indicator_help", "wma", "rsi", "macd", "bollinger_bands", "log_return",
    "cumulative_return", "compound_overnight_index", "correlation", "beta", "tracking_error",
    "sharpe_ratio", "sortino_ratio",
]
