import importlib
import pytest
import financial_data as fd
from financial_data.providers import stoxx

PAGE = b"""<script>window.chart_url_base = 'https://quotes.stoxx.com/api/v2/quote/delayed/series?isin=EU0009658152';
window.chart_data = [[1704153600000,100.0],[1704240000000,101.0]];</script>"""


def test_stoxx_sync_and_identity(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    monkeypatch.setattr(importlib.import_module('financial_data.sync'), '_request', lambda url: PAGE)
    fd.init()
    fd.register_stoxx_index('EURO50_NET', 'sx5t')
    assert fd.sync('EURO50_NET', full=True)[0]['rows_new'] == 2
    assert fd.sync('EURO50_NET', full=True)[0]['rows_ignored'] == 2
    assert fd.sync('EURO50_NET')[0]['rows_ignored'] >= 1
    assert fd.metadata('EURO50_NET')['adjustment'] == 'net total return'
    assert list(fd.get('EURO50_NET')) == [100, 101]
    with pytest.raises(ValueError, match='different index'):
        stoxx.fetch('sxxr', None, lambda url: PAGE)
