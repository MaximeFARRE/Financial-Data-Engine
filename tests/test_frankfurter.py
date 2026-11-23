import importlib
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

import financial_data as fd
from financial_data.providers import frankfurter

sync_module = importlib.import_module('financial_data.sync')
DATA = Path(__file__).parent / 'fixtures' / 'frankfurter_ecb.json'


def test_source_pair_filter_and_no_filling():
    urls = []
    def request(url):
        urls.append(url)
        return DATA.read_bytes()
    result = frankfurter.fetch('ECB/EUR/USD', '2024-01-01', request)
    assert [r['observation_date'] for r in result['observations']] == ['2024-01-02', '2024-01-03']
    assert result['unit'] == 'USD per EUR'
    assert '/providers/ecb/' in urls[0]
    assert parse_qs(urlparse(urls[0]).query)['base'] == ['EUR']
    with pytest.raises(ValueError):
        frankfurter.fetch('ECB/USD/EUR', None, request)


def test_bad_response_rejected():
    with pytest.raises(ValueError, match='invalid response'):
        frankfurter.fetch('ECB/EUR/USD', None, lambda _: b'{"message":"error"}')
    rows = json.loads(DATA.read_text())
    rows[0]['quote'] = 'GBP'
    with pytest.raises(ValueError, match='different currency'):
        frankfurter.fetch('ECB/EUR/USD', None, lambda _: json.dumps(rows).encode())
    rows[0]['quote'], rows[0]['rate'] = 'USD', 0
    with pytest.raises(ValueError, match='Invalid'):
        frankfurter.fetch('ECB/EUR/USD', None, lambda _: json.dumps(rows).encode())


def test_sync_revision_duplicate_and_error_atomic(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    fd.init()
    rows = json.loads(DATA.read_text())
    monkeypatch.setattr(sync_module, '_request', lambda _: json.dumps(rows).encode())
    fd.register_frankfurter_ecb_rate('FX', 'USD')
    assert fd.sync('FX', full=True)[0]['rows_new'] == 3
    assert fd.sync('FX', full=True)[0]['rows_ignored'] == 3
    assert fd.metadata('FX')['metadata']['source'] == 'ECB'
    assert fd.metadata('FX')['currency'] == 'USD'
    rows[1]['rate'] = 1.1
    assert fd.sync('FX', full=True)[0]['rows_modified'] == 1
    rows.append(rows[1])
    assert fd.sync('FX', full=True)[0]['status'] == 'error'
    assert fd.get('FX').loc['2024-01-02'] == 1.1
