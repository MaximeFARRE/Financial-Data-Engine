import pandas as pd
import pytest
import financial_data as fd


def test_weekend_holiday_negative_and_realized_availability():
    dates = pd.to_datetime(['2024-01-05', '2024-01-08', '2024-01-09', '2024-01-11'])
    rates = pd.Series([3.6, -3.6, 7.2], index=dates[:-1])
    result = fd.compound_overnight_index(rates, dates)
    assert result.index.equals(dates)
    assert result.iloc[0] == 100
    assert result.iloc[1] == pytest.approx(100 * (1 + .036 * 3 / 360))
    assert result.iloc[-1] == pytest.approx(100 * (1 + .036 * 3 / 360) * (1 - .036 / 360) * (1 + .072 * 2 / 360))
    # A later fixing cannot affect an already accrued interval.
    changed = rates.copy(); changed.iloc[-1] = 99
    assert fd.compound_overnight_index(changed, dates).iloc[:3].equals(result.iloc[:3])


def test_requires_exact_calendar_and_valid_factors():
    dates = pd.to_datetime(['2024-01-05', '2024-01-08', '2024-01-09'])
    rates = pd.Series([1., -1.], index=dates[:-1])
    with pytest.raises(ValueError, match='exactly'):
        fd.compound_overnight_index(rates.iloc[:1], dates)
    with pytest.raises(ValueError, match='finite'):
        fd.compound_overnight_index(rates.where(rates < 0), dates)
    with pytest.raises(ValueError, match='factor'):
        fd.compound_overnight_index(pd.Series([-20000., 0.], index=dates[:-1]), dates)
    with pytest.raises(ValueError, match='unique'):
        fd.compound_overnight_index(rates, pd.DatetimeIndex([dates[0], dates[0], dates[2]]))
    with pytest.raises(ValueError, match='basis'):
        fd.compound_overnight_index(rates, dates, day_basis=0)


def test_matches_ecb_public_index_over_weekend():
    dates = pd.to_datetime(['2019-10-01', '2019-10-02', '2019-10-03', '2019-10-04', '2019-10-07', '2019-10-08'])
    rates = pd.Series([-0.549, -0.551, -0.555, -0.553, -0.554], index=dates[:-1])
    expected = [100., 99.998475, 99.99694447, 99.99540285, 99.99079473, 99.98925598]
    assert fd.compound_overnight_index(rates, dates).to_numpy() == pytest.approx(expected, abs=5.1e-9)
