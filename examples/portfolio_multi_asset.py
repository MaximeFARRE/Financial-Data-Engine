"""Read a small multi-asset universe from an already initialized local database.

Register/sync the chosen series first; no synchronization or database writes
occur here. Use adjusted close explicitly for Yahoo, not fd.get's raw close.
Review quality, source terms, calendar and availability before any backtest.
"""
import pandas as pd
import financial_data as fd


def portfolio_inputs():
    required = ['AMUNDI_LQQ_ADJUSTED_NAV', 'YAHOO_VUSTX', 'GOLDPRICE_GOLD_USD']
    quality = fd.health().set_index('series_id').loc[required]
    print(quality[['first_data_date', 'last_data_date', 'currency', 'adjustment', 'issues']])
    return pd.concat({
        'lqq_nav_adjusted': fd.get('AMUNDI_LQQ_ADJUSTED_NAV'),
        'us_treasury_fund_usd': fd.get_prices('YAHOO_VUSTX')['adjusted_close'],
        'gold_usd_oz': fd.get('GOLDPRICE_GOLD_USD'),
        'eur_overnight': fd.get('EUR_OVERNIGHT_EONIA_ESTR'),
    }, axis=1).sort_index()  # union of native dates; no implicit filling


if __name__ == '__main__':
    print(portfolio_inputs().tail())
