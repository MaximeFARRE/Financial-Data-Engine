"""Offline catalog routing checks; source availability requires separate live tests."""
import importlib

import financial_data as fd
import pytest

reg = importlib.import_module('financial_data.register')
sync_mod = importlib.import_module('financial_data.sync')
cli = importlib.import_module('financial_data.cli')


def test_all_catalog_entries_have_registration_and_sync_routes(monkeypatch):
    catalog = fd.search_catalog()
    assert catalog.series_id.is_unique
    records = []
    monkeypatch.setattr(reg.database, 'write_series', records.append)
    monkeypatch.setattr(reg.yahoo, 'fetch', lambda ticker, start, request: {
        'prices': [], 'definition': {'name': ticker, 'symbol': ticker, 'timezone': 'UTC'},
        'currency': 'USD', 'instrument_type': 'ETF'})
    monkeypatch.setattr(reg.msci, 'fetch', lambda *args: {'observations': []})
    monkeypatch.setattr(reg.fred, 'fetch_public', lambda code, *args: {
        'definition': {'title': code}, 'frequency': 'D', 'unit': 'test', 'observations': []})
    for _, item in catalog.iterrows():
        if item.provider == 'computed':
            assert item.series_id == 'EUR_OVERNIGHT_EONIA_ESTR'
            continue
        assert item.provider in sync_mod.PROVIDERS, item.series_id
        count = len(records)
        reg._CATALOG_REGISTRARS.get(item.provider, reg._register_core_catalog)(item)
        assert len(records) == count + 1
        assert (records[-1]['series_id'], records[-1]['provider']) == (item.series_id, item.provider)


def test_yahoo_catalog_identity_checks_returned_symbol(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    fd.init()
    monkeypatch.setattr(reg.yahoo, 'fetch', lambda ticker, start, request: {
        'prices': [], 'definition': {'name': ticker, 'symbol': ticker, 'timezone': 'UTC'},
        'currency': 'EUR', 'instrument_type': 'ETF'})
    row = fd.search_catalog('YAHOO_IE00B1FZS467').iloc[0]
    reg._register_yahoo_catalog(row)
    info = fd.metadata(row.series_id)
    assert info['metadata']['isin'] == 'IE00B1FZS467'
    assert info['metadata']['identifier_mapping']['yahoo_symbol'] == row.provider_code
    row = row.copy()
    row['provider_code'] = 'WRONG.L'
    with pytest.raises(ValueError, match='does not match'):
        reg._register_yahoo_catalog(row)


def test_setup_initializes_registers_and_preserves_existing_db(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path / 'personal-test'))
    calls = []
    monkeypatch.setattr(cli, 'sync', lambda ids: calls.append(ids) or [{'series_id': sid, 'status': 'success'} for sid in ids])
    monkeypatch.setattr('sys.argv', ['financial-data', 'setup', 'SAFE_RATE_BROAD', 'GOLDPRICE_GOLD_USD'])
    assert cli.main() == 0
    assert calls == [['SAFE_RATE_BROAD', 'GOLDPRICE_GOLD_USD']]
    assert fd.metadata('SAFE_RATE_BROAD')['provider'] == 'safe_rate'
    assert cli.main() == 0
    assert len(fd.search('SAFE_RATE_BROAD')) == 1
    assert 'success' in capsys.readouterr().out


def test_setup_rejects_unknown_before_initialization(tmp_path, monkeypatch):
    target = tmp_path / 'untouched'
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(target))
    monkeypatch.setattr('sys.argv', ['financial-data', 'setup', 'NOT_A_CATALOG_ID'])
    with pytest.raises(SystemExit):
        cli.main()
    assert not target.exists()


def test_request_interval_rejects_invalid_values(monkeypatch):
    for value in ['NaN', '0', '61', 'bad']:
        monkeypatch.setenv('FINANCIAL_DATA_REQUEST_INTERVAL', value)
        with pytest.raises(ValueError, match='FINANCIAL_DATA_REQUEST_INTERVAL'):
            sync_mod._request('https://example.test')


def test_setup_continues_after_individual_registration_failure(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    real_register = cli.register_catalog
    def register(sid):
        if sid == 'SAFE_RATE_BROAD':
            raise ValueError('unavailable')
        real_register(sid)
    monkeypatch.setattr(cli, 'register_catalog', register)
    monkeypatch.setattr(cli, 'sync', lambda ids: [{'series_id': sid, 'status': 'success'} for sid in ids])
    monkeypatch.setattr('sys.argv', ['financial-data', 'setup', 'SAFE_RATE_BROAD', 'GOLDPRICE_GOLD_USD'])
    assert cli.main() == 1
    assert fd.metadata('GOLDPRICE_GOLD_USD')['provider'] == 'goldprice'


def test_request_interval_respects_provider_minimum(monkeypatch):
    sleeps = []
    monkeypatch.setenv('FINANCIAL_DATA_REQUEST_INTERVAL', '3')
    monkeypatch.setattr(sync_mod, '_last_request', 10.)
    monkeypatch.setattr(sync_mod.time, 'monotonic', lambda: 11.)
    monkeypatch.setattr(sync_mod.time, 'sleep', sleeps.append)
    class Response:
        status_code = 200
        content = b'ok'
    monkeypatch.setattr(sync_mod.requests, 'get', lambda *args, **kwargs: Response())
    assert sync_mod._request('https://example.test') == b'ok'
    assert sleeps == [2.]
