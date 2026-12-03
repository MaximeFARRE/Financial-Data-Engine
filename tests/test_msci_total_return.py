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


def test_hedged_variant_is_limited_and_verified(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    def hedged(url):
        value = json.loads(response(url))
        value.update(msci_index_code='124086', index_variant_type='DHED', ISO_currency_symbol='EUR')
        return json.dumps(value).encode()
    monkeypatch.setattr(importlib.import_module('financial_data.register'), '_request', hedged)
    monkeypatch.setattr(importlib.import_module('financial_data.sync'), '_request', hedged)
    fd.init()
    fd.register_catalog('MSCI_WORLD_HEDGED_EUR_NET_EUR')
    assert fd.metadata('MSCI_WORLD_HEDGED_EUR_NET_EUR')['adjustment'] == 'net total return, 100% hedged to EUR'
    assert fd.sync('MSCI_WORLD_HEDGED_EUR_NET_EUR', full=True)[0]['rows_new'] == 2
    with pytest.raises(ValueError, match='Unsupported'):
        msci.fetch('990100/DHED/EUR', None, hedged)
