import importlib
import json
import pytest
import financial_data as fd
from financial_data.providers import msci


def response(url):
    return json.dumps({'msci_index_code': '990100', 'index_variant_type': 'NETR', 'ISO_currency_symbol': 'USD',
        'indexes': {'INDEX_LEVELS': [{'calc_date': 20240101, 'level_eod': 100.0},
                                     {'calc_date': 20240102, 'level_eod': 101.0}]}}).encode()


def test_msci_sync_and_identity(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    monkeypatch.setattr(importlib.import_module('financial_data.sync'), '_request', response)
    fd.init()
    fd.register_msci_index('WORLD_NET', 'MSCI World Net', '990100')
    assert fd.sync('WORLD_NET', full=True)[0]['rows_new'] == 2
    assert fd.sync('WORLD_NET', full=True)[0]['rows_ignored'] == 2
    assert fd.sync('WORLD_NET')[0]['rows_ignored'] >= 1
    assert fd.metadata('WORLD_NET')['adjustment'] == 'net total return'
    assert list(fd.get('WORLD_NET')) == [100, 101]
    with pytest.raises(ValueError, match='different index'):
        msci.fetch('990100/GRTR/USD', None, response)
    with pytest.raises(ValueError, match='NETR-or-GRTR'):
        msci.fetch('990100/STRD/USD', None, response)
