import importlib

import pandas as pd
import pytest

import financial_data as fd
from financial_data.providers import cboe, stooq

sync_module = importlib.import_module("financial_data.sync")


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    fd.init()


def test_stooq_parse_missing_volume_and_block():
    sample = b'Date,Open,High,Low,Close\n2024-01-05,10,12,9,11\n2024-01-08,11,12,10,12\n'
    data = stooq.fetch('aapl.us', None, lambda url: sample)
    assert data['prices'][0]['volume'] is None
    assert data['prices'][1]['session_date'] == '2024-01-08'
    with pytest.raises(ValueError, match='non-CSV'):
        stooq.fetch('aapl.us', None, lambda url: b'<html>verify browser</html>')


def test_cboe_vvix_and_bad_csv():
    data = cboe.fetch('VVIX', None, lambda url: b'DATE,VVIX\n01/05/2024,95.2\n')
    assert data['prices'][0]['close'] == 95.2
    assert data['prices'][0]['open'] is None
    with pytest.raises(ValueError, match='CSV'):
        cboe.fetch('VIX', None, lambda url: b'error')


def test_cboe_strategy_definition_and_sync(db, monkeypatch):
    monkeypatch.setattr(sync_module, '_request', lambda url: b'DATE,BXY\n01/02/2008,200\n01/03/2008,201\n')
    fd.register_cboe_series('BUYWRITE', 'BXY')
    info = fd.metadata('BUYWRITE')
    assert info['adjustment'] == 'total return'
    assert info['currency'] == 'USD'
    assert info['metadata']['launch_date'] == '2009-09-18'
    assert info['metadata']['pre_launch_history'] == 'back-tested'
    assert fd.sync('BUYWRITE', full=True)[0]['rows_new'] == 2
    assert fd.sync('BUYWRITE', full=True)[0]['rows_ignored'] == 2
    assert list(fd.get('BUYWRITE')) == [200, 201]


def test_sync_idempotence_corrections_and_missing_sessions(db, monkeypatch):
    state = {'v': '11'}
    def request(url):
        if 'stooq.com' in url:
            return b'Date,Open,High,Low,Close,Volume\n2024-01-05,10,12,9,11,100\n2024-01-08,11,13,10,12,\n'
        return f'DATE,OPEN,HIGH,LOW,CLOSE\n01/05/2024,10,12,9,{state["v"]}\n'.encode()
    monkeypatch.setattr(sync_module, '_request', request)
    fd.register_stooq_series('A', 'Asset', 'aapl.us', 'USD')
    fd.register_cboe_series('VIX', 'VIX')
    assert [r['rows_new'] for r in fd.sync(['A', 'VIX'])] == [2, 1]
    assert [r['rows_ignored'] for r in fd.sync(['A', 'VIX'])] == [1, 1]
    assert list(fd.get('A').index.day) == [5, 8]
    assert pd.isna(fd.get_prices('A')['volume'].iloc[1])
    assert pd.isna(fd.get_prices('VIX')['open'].iloc[0])
    assert fd.metadata('A')['adjustment'] == 'unknown'
    assert fd.metadata('VIX')['currency'] is None
    state['v'] = '12'
    assert fd.sync('VIX', full=True)[0]['rows_modified'] == 1
    assert fd.get('VIX').iloc[0] == 12


def test_no_data_does_not_overwrite(db, monkeypatch):
    fd.register_stooq_series('A', 'Asset', 'aapl.us', 'USD')
    monkeypatch.setattr(sync_module, '_request', lambda url: b'<html>verification required</html>')
    result = fd.sync('A')[0]
    assert result['status'] == 'error'
    assert fd.get('A').empty
