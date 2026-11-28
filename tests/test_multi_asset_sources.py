import importlib

import pytest
import financial_data as fd
from financial_data.providers import ecb, goldprice, safe_rate

sync_module = importlib.import_module('financial_data.sync')

SAFE = b'''# attribution required
code,ticker,name,date,level,return_since_rebalance_pct,rebalance_date
broad,SR-UST-TR,US Treasury,2024-01-02,101.1,1.1,2023-12-29
0103,SR-UST-TR-0103,US Treasury 1-3,2024-01-02,102,2,2023-12-29
broad,SR-UST-TR,US Treasury,2024-01-03,101.2,1.2,2023-12-29
'''
GOLD = b'''date,close_usd_per_troy_oz
2024-01-02,2060
2024-01-03,2050
# Source: GoldPrice.com
'''
EST = b'''KEY,FREQ,TITLE_COMPL,TIME_PERIOD,OBS_VALUE,OBS_STATUS,UNIT_MEASURE,UNIT_MULT
EST.B.EU000A2QQF08.CI,B,Compounded euro rate index,2024-01-02,100,A,IX,0
EST.B.EU000A2QQF08.CI,B,Compounded euro rate index,2024-01-03,100.01,A,IX,0
'''


def test_est_unit_measure_and_discovery():
    result = ecb.fetch('EST/B.EU000A2QQF08.CI', None, lambda _: EST)
    assert result['unit'] == 'IX' and result['frequency'] == 'B'
    assert ecb.discover('EST', 'B.EU000A2QQF08.CI', lambda _: EST)[0]['unit'] == 'IX'
    with pytest.raises(ValueError, match='unit'):
        ecb.fetch('EST/B.EU000A2QQF08.CI', None, lambda _: EST.replace(b',IX,0', b',,0'))


def test_safe_and_gold_parse_and_validate():
    assert safe_rate.fetch('broad', '2024-01-03', lambda _: SAFE)['observations'][0]['value'] == 101.2
    assert len(goldprice.fetch('GOLD_USD_OZ', None, lambda _: GOLD)['observations']) == 2
    with pytest.raises(ValueError):
        safe_rate.fetch('invalid', None, lambda _: SAFE)
    with pytest.raises(ValueError):
        goldprice.fetch('GOLD_USD_OZ', None, lambda _: GOLD.replace(b'2060', b'-1'))


def test_catalog_sync_shared_csv_and_idempotence(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    fd.init()
    for sid in ('SAFE_RATE_BROAD', 'SAFE_RATE_0103', 'GOLDPRICE_GOLD_USD', 'ECB_ESTR_COMPOUNDED'):
        fd.register_catalog(sid)
    calls = []
    def request(url):
        calls.append(url)
        return SAFE if 'saferate' in url else GOLD if 'goldprice' in url else EST
    monkeypatch.setattr(sync_module, '_request', request)
    results = fd.sync(['SAFE_RATE_BROAD', 'SAFE_RATE_0103', 'GOLDPRICE_GOLD_USD', 'ECB_ESTR_COMPOUNDED'], full=True)
    assert [r['status'] for r in results] == ['success'] * 4
    assert calls.count(safe_rate.URL) == 1
    assert fd.metadata('SAFE_RATE_BROAD')['adjustment'] == 'total return'
    assert len(fd.get('SAFE_RATE_BROAD')) == 2
    assert fd.sync('SAFE_RATE_BROAD', full=True)[0]['rows_ignored'] == 2
    monkeypatch.setattr(sync_module, '_request', lambda _: b'broken')
    assert fd.sync('SAFE_RATE_BROAD', full=True)[0]['status'] == 'error'
    assert len(fd.get('SAFE_RATE_BROAD')) == 2


def test_adjusted_price_anomalies_are_reported_even_on_split():
    from financial_data.validate import prices
    rows = [dict(session_date=day, open=1., high=1., low=1., close=1., volume=None, adjusted_close=value)
            for day, value in [('2024-01-02', 1.), ('2024-01-03', 10.)]]
    quality = prices(rows, [{'effective_date': '2024-01-03', 'action_type': 'split'}])
    assert quality['adjusted_extreme_moves']['sample_dates'] == ['2024-01-03']
    rows[0]['adjusted_close'] = float('nan')
    with pytest.raises(ValueError, match='adjusted_close'):
        prices(rows)
