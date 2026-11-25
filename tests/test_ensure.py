import importlib
import json
from io import BytesIO

import pytest
from openpyxl import Workbook
import financial_data as fd
from financial_data.providers import openfigi

sync_module = importlib.import_module('financial_data.sync')


def workbook(ticker='DIA'):
    w = Workbook(); sheet = w.active; sheet.title = 'navhist'
    sheet.append(['Fund Name:', 'Fund ' + ticker]); sheet.append(['Ticker Symbol:', ticker]); sheet.append([])
    sheet.append(['Date', 'NAV']); sheet.append(['02-Jan-2024', 100]); sheet.append(['03-Jan-2024', 102])
    out = BytesIO(); w.save(out); return out.getvalue()


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path)); fd.init()


def test_ensure_new_ticker_and_repeat(db, monkeypatch):
    monkeypatch.setattr(sync_module, '_request', lambda url: workbook())
    result = fd.ensure('DIA', provider='ssga')
    assert result['series_id'] == 'SSGA_DIA_NAV'
    assert result['adjustment'] == 'unadjusted NAV'
    assert result['observations'] == 2
    assert list(fd.get_prices(result['series_id'])['close']) == [100, 102]
    again = fd.ensure('DIA', provider='ssga')
    assert again['series_id'] == result['series_id'] and again['sync']['rows_new'] == 0


def test_ensure_isin_matches_same_fund(db, monkeypatch):
    def request(url, *, payload=None):
        if payload is not None:
            assert payload == [{'idType': 'ID_ISIN', 'idValue': 'US1234567890'}]
            return json.dumps([{'data': [{'ticker': 'DIA', 'exchCode': 'US', 'securityType': 'ETP'},
                                         {'ticker': 'DIA', 'exchCode': 'UA', 'securityType': 'ETP'}]}]).encode()
        return workbook()
    monkeypatch.setattr(sync_module, '_request', request)
    result = fd.ensure('US1234567890')
    assert result['series_id'] == 'SSGA_DIA_NAV' and result['observations'] == 2
    assert fd.ensure('DIA', provider='ssga')['series_id'] == result['series_id']


def test_ensure_rejects_ambiguity_and_wrong_match(db, monkeypatch):
    fd.register_stooq_series('ONE', 'one', 'same.us', 'USD')
    fd.register_stooq_series('TWO', 'two', 'same.us', 'USD')
    with pytest.raises(ValueError, match='Ambiguous'):
        fd.ensure('same.us')
    with pytest.raises(ValueError, match='Ambiguous'):
        openfigi.us_etf_ticker('US1234567890', lambda url, payload: json.dumps([{'data': [
            {'ticker': 'DIA', 'exchCode': 'US', 'securityType': 'ETP'},
            {'ticker': 'SPY', 'exchCode': 'US', 'securityType': 'ETP'}]}]).encode())
    monkeypatch.setattr(sync_module, '_request', lambda url: workbook('SPY'))
    with pytest.raises(ValueError, match='different ticker'):
        fd.ensure('DIA', provider='ssga')


def test_ensure_catalog_and_sync_failure(db, monkeypatch):
    monkeypatch.setattr(sync_module, '_request', lambda url: b'DATE,VVIX\n01/05/2024,95.2\n')
    result = fd.ensure('CBOE_VVIX')
    assert result['observations'] == 1
    monkeypatch.setattr(sync_module, '_request', lambda url: b'bad')
    with pytest.raises(RuntimeError, match='Synchronization failed'):
        fd.ensure('CBOE_VVIX')


def test_unknown_isin_and_provider_error(db, monkeypatch):
    monkeypatch.setattr(sync_module, '_request', lambda url, payload=None: b'[{"warning":"No identifier found"}]')
    with pytest.raises(LookupError, match='No supported'):
        fd.ensure('US1234567890')
    with pytest.raises(ValueError, match='Unsupported provider'):
        fd.ensure('DIA', provider='invented')


def test_unqualified_ticker_ambiguous_before_registration(db, monkeypatch):
    data = [{'ticker': 'DIA', 'exchCode': 'US', 'securityType': 'ETP', 'shareClassFIGI': 'FUND'},
            {'ticker': 'DIA', 'exchCode': 'LN', 'securityType': 'Common Stock', 'shareClassFIGI': 'OTHER'}]
    monkeypatch.setattr(sync_module, '_request', lambda url, payload=None: json.dumps([{'data': data}]).encode())
    with pytest.raises(ValueError, match='Ambiguous ticker'):
        fd.ensure('DIA')
    assert fd.search('SSGA_DIA_NAV').empty


def test_ensure_returns_json_serializable_result(db, monkeypatch):
    monkeypatch.setattr(sync_module, '_request', lambda url: workbook())
    result = fd.ensure('DIA', provider='ssga')
    assert json.loads(json.dumps(result))['first_date'] == '2024-01-02'


def test_first_sync_requests_full_history(db, monkeypatch):
    fd.register_price_series('A', 'A', 'A', 'USD')
    calls = []
    def fetch(code, full, request):
        calls.append(full)
        return {'prices': [{'session_date': '2024-01-02', 'open': 1, 'high': 1, 'low': 1,
                            'close': 1, 'volume': None, 'adjusted_close': None, 'quality': None}]}
    monkeypatch.setattr(sync_module.alpha_vantage, 'fetch', fetch)
    assert fd.ensure('A')['observations'] == 1
    assert fd.ensure('A')['observations'] == 1
    assert calls == [True, False]


def test_case_insensitive_id_collision_is_not_guessed(db):
    fd.register_series('ABC', 'first', 'fred', 'ONE', 'D', 'index')
    fd.register_series('abc', 'second', 'fred', 'TWO', 'D', 'index')
    with pytest.raises(ValueError, match='Ambiguous series ID'):
        fd.ensure('ABC')
    with pytest.raises(ValueError, match='boolean'):
        fd.ensure('ABC', full='yes')
