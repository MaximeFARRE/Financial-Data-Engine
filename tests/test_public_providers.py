import importlib
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

import financial_data as fd
from financial_data.providers import treasury_fiscal, world_bank

sync_module = importlib.import_module('financial_data.sync')
FIXTURES = Path(__file__).parent / 'fixtures'


def fixture(name):
    return (FIXTURES / name).read_bytes()


def wb_request(url):
    if '/country/' not in url:
        return fixture('world_bank_metadata.json')
    page = parse_qs(urlparse(url).query)['page'][0]
    return fixture(f'world_bank_page{page}.json')


def treasury_request(url):
    page = parse_qs(urlparse(url).query)['page[number]'][0]
    return fixture(f'treasury_page{page}.json')


def test_world_bank_pagination_missing_and_identity():
    data = world_bank.fetch('FRA/NY.GDP.MKTP.CD', None, wb_request)
    assert data['frequency'] == 'A'
    assert len(data['observations']) == 3
    assert data['observations'][1]['value'] is None
    assert data['observations'][0]['observation_date'] == '2024-01-01'
    with pytest.raises(ValueError):
        world_bank.fetch('USA/NY.GDP.MKTP.CD', None, wb_request)
    with pytest.raises(ValueError):
        world_bank.fetch('FRA/NY.GDP.MKTP.CD', None, lambda _: b'[{"message":"quota"}]')


def test_treasury_pagination_missing_and_error():
    data = treasury_fiscal.fetch('tot_pub_debt_out_amt', None, treasury_request)
    assert [x['value'] for x in data['observations']] == [100.25, None, 120.5]
    assert data['frequency'] == 'irregular'
    with pytest.raises(ValueError):
        treasury_fiscal.fetch('tot_pub_debt_out_amt', None, lambda _: b'{"error":"quota"}')


def test_sync_idempotent_and_failure_atomic(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    fd.init()
    def request(url):
        return wb_request(url) if 'worldbank' in url else treasury_request(url)
    monkeypatch.setattr(sync_module, '_request', request)
    fd.register_world_bank_series('GDP_FR', 'GDP France', 'FRA/NY.GDP.MKTP.CD', 'current USD')
    fd.register_treasury_debt_series('US_DEBT', 'tot_pub_debt_out_amt')
    assert [r['rows_new'] for r in fd.sync(['GDP_FR', 'US_DEBT'], full=True)] == [3, 3]
    assert [r['rows_ignored'] for r in fd.sync(['GDP_FR', 'US_DEBT'], full=True)] == [3, 3]
    assert fd.metadata('GDP_FR')['frequency'] == 'A'
    assert fd.metadata('US_DEBT')['frequency'] == 'irregular'
    assert fd.metadata('US_DEBT')['currency'] == 'USD'
    def failed(url):
        if 'page%5Bnumber%5D=2' in url:
            raise RuntimeError('Provider HTTP error 429')
        return request(url)
    monkeypatch.setattr(sync_module, '_request', failed)
    assert fd.sync('US_DEBT', full=True)[0]['status'] == 'error'
    assert len(fd.get('US_DEBT')) == 3


def test_incomplete_pagination_rejected():
    def short(url):
        if 'page=2' in url:
            data = json.loads(fixture('world_bank_page2.json'))
            data[1] = []
            return json.dumps(data).encode()
        return wb_request(url)
    with pytest.raises(ValueError, match='Incomplete'):
        world_bank.fetch('FRA/NY.GDP.MKTP.CD', None, short)


def test_transport_retries_only_expected_statuses(monkeypatch):
    class Response:
        def __init__(self, status, content=b'', headers=None):
            self.status_code = status
            self.content = content
            self.headers = headers or {}
    replies = [Response(503, headers={'Retry-After': '1'}), Response(200, b'ok')]
    waits = []
    monkeypatch.setattr(sync_module.requests, 'get', lambda *args, **kwargs: replies.pop(0))
    monkeypatch.setattr(sync_module.time, 'sleep', waits.append)
    assert sync_module._request('https://example.invalid') == b'ok'
    assert 1 in waits
    monkeypatch.setattr(sync_module.requests, 'get', lambda *args, **kwargs: Response(401))
    with pytest.raises(RuntimeError, match='401'):
        sync_module._request('https://example.invalid?api_key=secret')


def test_world_bank_revisions_preserved(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    fd.init()
    state = {'value': 100.0}
    def changed(url):
        raw = wb_request(url)
        if '/country/' in url and parse_qs(urlparse(url).query)['page'][0] == '1':
            data = json.loads(raw)
            data[1][0]['value'] = state['value']
            return json.dumps(data).encode()
        return raw
    monkeypatch.setattr(sync_module, '_request', changed)
    fd.register_world_bank_series('GDP_FR', 'France GDP', 'FRA/NY.GDP.MKTP.CD', 'current USD')
    assert fd.sync('GDP_FR', full=True)[0]['rows_new'] == 3
    state['value'] = 101.0
    assert fd.sync('GDP_FR', full=True)[0]['rows_modified'] == 1
    assert fd.get('GDP_FR').loc['2024-01-01'] == 101.0
