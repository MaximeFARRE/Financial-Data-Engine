import importlib
import pytest
import financial_data as fd
from financial_data.providers import fred


def response(url, unit='Percent'):
    if '/data/' in url:
        return f'''<table aria-label="metadata - Example"><tr><th>Title</th><td>Example</td></tr>
        <tr><th>Series ID</th><td>TEST</td></tr><tr><th>Source</th><td>Source</td></tr>
        <tr><th>Seasonal Adjustment</th><td>Not Seasonally Adjusted</td></tr>
        <tr><th>Frequency</th><td>Daily</td></tr><tr><th>Units</th><td>{unit}</td></tr></table>'''.encode()
    return b'observation_date,TEST\n2024-01-01,1.5\n2024-01-02,\n'


def test_public_fred_full_incremental_and_metadata_guard(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    monkeypatch.setattr(importlib.import_module('financial_data.sync'), '_request', response)
    fd.init()
    fd.register_fred_public('TEST_PUBLIC', 'TEST')
    assert fd.sync('TEST_PUBLIC', full=True)[0]['rows_new'] == 2
    assert fd.get('TEST_PUBLIC').isna().sum() == 1
    assert fd.sync('TEST_PUBLIC', full=True)[0]['rows_ignored'] == 2
    assert fd.sync('TEST_PUBLIC')[0]['rows_new'] == 0
    monkeypatch.setattr(importlib.import_module('financial_data.sync'), '_request', lambda url: response(url, unit='Index'))
    assert fd.sync('TEST_PUBLIC')[0]['status'] == 'error'
    with pytest.raises(ValueError, match='point-in-time'):
        fd.get('TEST_PUBLIC', as_of='2024-01-01')


def test_public_fred_rejects_wrong_series_or_csv():
    with pytest.raises(ValueError, match='different series'):
        fred.fetch_public('OTHER', None, response)
    with pytest.raises(ValueError, match='columns'):
        fred.fetch_public('TEST', None, lambda url: response(url) if '/data/' in url else b'observation_date,OTHER\n')
