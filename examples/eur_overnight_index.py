"""Create an illustrative EONIA/€STR realized accrual series from a local DB.

Register and sync ECB_EONIA_RATE, ECB_ESTR_RATE and a daily ECB EUR/USD
reference-rate series first. Then run with an explicit output CSV path.
This does not write to the database. Source revisions and publication timing
are not captured: this is not a point-in-time tradable strategy.
"""
import sys
import pandas as pd
import financial_data as fd


def main(output, calendar_series):
    start, cutoff = pd.Timestamp('1999-01-04'), pd.Timestamp('2019-10-01')
    eonia = fd.get('ECB_EONIA_RATE')
    estr = fd.get('ECB_ESTR_RATE')
    fx = fd.get(calendar_series)
    calendar = pd.DatetimeIndex(fx.dropna().index)
    # The final calendar date is the end of the preceding accrual interval.
    calendar = calendar[calendar >= start]
    if len(calendar) < 2 or calendar[0] != start or cutoff not in calendar:
        raise ValueError("calendar must cover 1999-01-04 and the 2019-10-01 cutover")
    eonia = eonia.loc[(eonia.index >= start) & (eonia.index < cutoff)]
    estr = estr.loc[(estr.index >= cutoff) & (estr.index < calendar[-1])]
    rates = pd.concat([eonia, estr]).sort_index()
    if not rates.index.equals(calendar[:-1]):
        raise ValueError('Rate dates do not match the independently supplied ECB FX dates')
    levels = fd.compound_overnight_index(rates, calendar)
    levels.to_csv(output, header=True)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Usage: python examples/eur_overnight_index.py OUTPUT.csv ECB_EURUSD_SERIES_ID')
    main(sys.argv[1], sys.argv[2])
