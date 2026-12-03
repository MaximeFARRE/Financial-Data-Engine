import importlib
import json
import pandas as pd
import pytest
import financial_data as fd
from financial_data.providers import amundi

sync_module = importlib.import_module('financial_data.sync')


def amundi_response(isin='FR0010342592', indicator='countervalorisedAdjustedNAV'):
    return json.dumps({'products': [{'productId': isin, 'currencies': {'CURRENCY': 'EUR'},
        'historics': [{'indicator': indicator, 'historicalData': [
            {'date': 1419984000000, 'data': 557.90664},
            {'date': 1420156800000, 'data': 559.67417}]}]}]}).encode()


def test_amundi_catalog_register_sync_and_provider_guards(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path));fd.init()
    calls = []
    def request(url, *, payload=None):
        calls.append((url, payload));return amundi_response()
    monkeypatch.setattr(sync_module, '_request', request)
    fd.register_catalog('AMUNDI_LQQ_ADJUSTED_NAV')
    result = fd.sync('AMUNDI_LQQ_ADJUSTED_NAV', full=True)[0]
    assert result['status'] == 'success' and result['rows_new'] == 2
    assert fd.get('AMUNDI_LQQ_ADJUSTED_NAV').iloc[-1] == pytest.approx(559.67417)
    assert calls[0][1]['productIds'] == ['FR0010342592']
    with pytest.raises(ValueError, match='different'):
        amundi.fetch('FR0010342592/adjusted_nav', None, lambda u, payload: amundi_response('FR0010755611'))


def test_amundi_extended_code_verifies_share_class_currency():
    code = 'IE000FSN19U2/adjusted_nav/USD'
    def response(currency):
        value = json.loads(amundi_response('IE000FSN19U2'))
        value['products'][0]['currencies']['CURRENCY'] = currency
        return json.dumps(value).encode()
    assert len(amundi.fetch(code, None, lambda u, payload: response('USD'))['observations']) == 2
    with pytest.raises(ValueError, match='currency changed'):
        amundi.fetch(code, None, lambda u, payload: response('EUR'))
    invalid = json.loads(response('USD'))
    invalid['products'][0]['historics'][0]['historicalData'][0]['data'] = 0
    with pytest.raises(ValueError, match='Invalid Amundi observation'):
        amundi.fetch(code, None, lambda u, payload: json.dumps(invalid).encode())
    with pytest.raises(ValueError, match='Unsupported'):
        amundi.fetch('not-an-isin/adjusted_nav/USD', None, lambda u, payload: b'')


def test_amundi_catalog_preserves_usd_and_unknown_benchmark_currency(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    fd.init()
    nav = 'AMUNDI_IE000FSN19U2_ADJUSTED_NAV'
    benchmark = 'AMUNDI_IE000FSN19U2_BENCHMARK'
    fd.register_catalog(nav)
    fd.register_catalog(benchmark)
    assert fd.metadata(nav)['currency'] == 'USD'
    assert fd.metadata(benchmark)['currency'] is None


def test_eur_index_uses_local_sources_and_reports_tail_lag(monkeypatch):
    eon_dates = pd.to_datetime(['1999-01-04', '2019-09-30'])
    estr_dates = pd.to_datetime(['2019-10-01', '2019-10-02'])
    cal = pd.to_datetime(['1999-01-04', '2019-09-30', '2019-10-01', '2019-10-02', '2019-10-03', '2019-10-04'])
    data = {'ECB_EONIA_RATE': pd.Series([3.2, -.451], index=eon_dates),
            'ECB_ESTR_RATE': pd.Series([-.549, -.551], index=estr_dates),
            'ECB_EXR_D_USD_EUR_SP00_A': pd.Series(1., index=cal)}
    monkeypatch.setattr('financial_data.api.get', lambda sid: data[sid])
    definitions = {'ECB_EONIA_RATE': ('EON/D.EONIA_TO.RATE', 'D', 'PC'),
                   'ECB_ESTR_RATE': ('EST/B.EU000A2X2A25.WT', 'B', 'PC'),
                   'ECB_EXR_D_USD_EUR_SP00_A': ('EXR/D.USD.EUR.SP00.A', 'D', 'USD')}
    monkeypatch.setattr('financial_data.api.metadata', lambda sid: dict(zip(
        ['provider', 'provider_code', 'frequency', 'unit'], ('ecb', *definitions[sid]))))
    result = fd.eur_overnight_index()
    assert result.index[-1] == pd.Timestamp('2019-10-03')
    assert result.attrs['calendar_last_date'].startswith('2019-10-04')
    data['ECB_ESTR_RATE'] = data['ECB_ESTR_RATE'].iloc[1:]
    with pytest.raises(ValueError, match='exactly'):
        fd.eur_overnight_index()


def test_health_exposes_recorded_history_and_known_issue(tmp_path, monkeypatch):
    from financial_data import database
    from datetime import datetime, timezone
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path)); fd.init()
    database.write_series(dict(series_id='Y', name='CL2', kind='market', provider='yahoo',
        provider_code='CL2.PA', frequency='D', unit='EUR', currency='EUR', value_kind='price', adjustment='split-adjusted'))
    now = datetime.now(timezone.utc)
    database.write_log(dict(series_id='Y', provider='yahoo', started_at=now, finished_at=now,
        status='success', quality={'adjusted_extreme_moves': {'count': 1}}))
    report = fd.health().set_index('series_id').loc['Y']
    assert 'historical_adjusted_extreme_moves' in report['issues']
    assert 'known_quality_issue' in report['issues']
    assert report['currency'] == 'EUR' and report['observations'] == 0


def test_derived_catalog_registers_sources_and_virtual_metadata(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path)); fd.init()
    assert len(fd.search_catalog('EUR_OVERNIGHT_EONIA_ESTR')) == 1
    fd.register_catalog('EUR_OVERNIGHT_EONIA_ESTR')
    assert fd.metadata('EUR_OVERNIGHT_EONIA_ESTR')['provider'] == 'computed'
    assert len(fd.search('ECB_ESTR_RATE')) == 1
    with pytest.raises(ValueError, match='point-in-time'):
        fd.get('EUR_OVERNIGHT_EONIA_ESTR', as_of='2020-01-01')


def test_derived_sync_propagates_source_failure(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path)); fd.init()
    monkeypatch.setattr(sync_module, '_request', lambda *args, **kwargs: (_ for _ in ()).throw(ValueError('offline')))
    result = fd.sync('EUR_OVERNIGHT_EONIA_ESTR', full=True)[0]
    assert result['status'] == 'error' and len(result['sources']) == 3
    with pytest.raises(RuntimeError, match='Synchronization failed'):
        fd.ensure('EUR_OVERNIGHT_EONIA_ESTR')


def test_health_uses_latest_observation_revision(tmp_path, monkeypatch):
    from financial_data import database
    from datetime import datetime, timezone, timedelta
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path)); fd.init()
    fd.register_series('T', 'Test', 'ecb', 'EXR/D.USD.EUR.SP00.A', 'D', 'USD')
    now = datetime.now(timezone.utc)
    database.write_observations([dict(series_id='T', observation_date='2024-01-02', value=1.0, fetched_at=now)])
    database.write_observations([dict(series_id='T', observation_date='2024-01-02', value=None, fetched_at=now + timedelta(seconds=1))])
    report = fd.health().set_index('series_id').loc['T']
    assert report['observations'] == 0 and 'no_observations' in report['issues']
