import importlib
import pytest
import financial_data as fd
from financial_data.providers import stockquote

CSV = b'Date,Open,High,Low,Close,Adj Close,Volume\n2024-01-03,101,101,101,101,101,0\n2024-01-02,100,100,100,100,100,0\n'


def test_sp500_total_return_sync(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    monkeypatch.setattr(importlib.import_module('financial_data.sync'), '_request', lambda url: CSV)
    fd.init()
    fd.register_sp500_total_return()
    assert fd.sync('SP500_TOTAL_RETURN', full=True)[0]['rows_new'] == 2
    assert fd.sync('SP500_TOTAL_RETURN', full=True)[0]['rows_ignored'] == 2
    assert fd.sync('SP500_TOTAL_RETURN')[0]['rows_ignored'] >= 1
    assert fd.metadata('SP500_TOTAL_RETURN')['adjustment'] == 'total return'
    assert list(fd.get('SP500_TOTAL_RETURN')) == [100, 101]
    with pytest.raises(ValueError, match='Unsupported'):
        stockquote.fetch('^GSPC', None, lambda url: CSV)


def test_stockquote_rejects_large_history_gap():
    data = b'Date,Close\n2024-02-01,110\n2024-01-01,100\n'
    with pytest.raises(ValueError, match='gap'):
        stockquote.fetch('^SP500TR', None, lambda url: data)
