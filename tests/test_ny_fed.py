import importlib
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

import financial_data as fd
from financial_data.providers import ny_fed

sync_module = importlib.import_module('financial_data.sync')
DATA = Path(__file__).parent / 'fixtures' / 'ny_fed_sofr.json'


def test_rates_format_flags_and_dates():
    urls = []
    def request(url):
        urls.append(url)
        return DATA.read_bytes()
    result = ny_fed.fetch('SOFR', '2024-01-01', request)
    assert result['frequency'] == 'D' and result['unit'] == 'percent per annum'
    assert [r['observation_date'] for r in result['observations']] == ['2024-01-08', '2024-01-05']
    assert json.loads(result['observations'][0]['status']) == {'revision': 'Y', 'footnote': 1}
    assert parse_qs(urlparse(urls[0]).query)['startDate'] == ['2024-01-01']
    assert all('published_at' not in r for r in result['observations'])


def test_errors_and_wrong_type():
    with pytest.raises(ValueError, match='invalid response'):
        ny_fed.fetch('SOFR', None, lambda url: b'{"error":"quota"}')
    with pytest.raises(ValueError, match='different rate'):
        ny_fed.fetch('EFFR', None, lambda url: DATA.read_bytes())


def test_sync_idempotence_and_corrections(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    fd.init()
    payload = json.loads(DATA.read_text())
    monkeypatch.setattr(sync_module, '_request', lambda url: json.dumps(payload).encode())
    fd.register_ny_fed_rate('SOFR', 'SOFR')
    assert fd.sync('SOFR', full=True)[0]['rows_new'] == 2
    assert fd.sync('SOFR', full=True)[0]['rows_ignored'] == 2
    assert list(fd.get('SOFR').index.day) == [5, 8]
    assert fd.metadata('SOFR')['unit'] == 'percent per annum'
    payload['refRates'][0]['percentRate'] = 5.32
    assert fd.sync('SOFR', full=True)[0]['rows_modified'] == 1
    assert fd.get('SOFR').iloc[-1] == 5.32
    payload['refRates'].append(payload['refRates'][0])
    assert fd.sync('SOFR', full=True)[0]['status'] == 'error'
    assert fd.get('SOFR').iloc[-1] == 5.32


def test_detail_fields_and_average_index(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    fd.init()
    sofr = json.loads(DATA.read_text())
    average = {'refRates': [{'effectiveDate': '2024-01-05', 'type': 'SOFRAI', 'average30day': 5.34801, 'average90day': 5.35991, 'average180day': 5.35968, 'index': 1.11577724, 'revisionIndicator': ''}]}
    monkeypatch.setattr(sync_module, '_request', lambda url: json.dumps(average if 'sofrai/' in url else sofr).encode())
    fd.register_ny_fed_rate('VOLUME', 'SOFR.volumeInBillions')
    fd.register_ny_fed_rate('INDEX', 'SOFRAI.index')
    fd.register_ny_fed_rate('AVG', 'SOFRAI.average30day')
    fd.register_ny_fed_rate('P1', 'SOFR.percentPercentile1')
    results = fd.sync(['VOLUME', 'INDEX', 'AVG', 'P1'], full=True)
    assert [r['rows_new'] for r in results] == [2, 1, 1, 1]
    assert fd.metadata('VOLUME')['unit'] == 'USD billions'
    assert fd.metadata('INDEX')['unit'] == 'index' and fd.metadata('INDEX')['currency'] is None
    assert fd.get('INDEX').iloc[0] == 1.11577724
    assert fd.get('AVG').iloc[0] == 5.34801
    assert fd.get('P1').iloc[0] == 5.28
    sofr['refRates'][0]['percentPercentile1'] = 'NA'
    assert fd.sync('P1', full=True)[0]['rows_modified'] == 1
    assert fd.get('P1').isna().all()
    with pytest.raises(ValueError):
        fd.register_ny_fed_rate('BAD', 'SOFRAI')


def test_batch_reuses_one_response(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    fd.init()
    calls = []
    def request(url):
        calls.append(url)
        return DATA.read_bytes()
    monkeypatch.setattr(sync_module, '_request', request)
    fd.register_ny_fed_rate('RATE', 'SOFR')
    fd.register_ny_fed_rate('VOLUME', 'SOFR.volumeInBillions')
    results = fd.sync(['RATE', 'VOLUME'], full=True)
    assert [r['rows_new'] for r in results] == [2, 2]
    assert len(calls) == 1


def test_effr_historical_field_only_when_available():
    sample = {'refRates': [
        {'type': 'EFFR', 'effectiveDate': '2015-01-02', 'percentRate': 0.12, 'intraDayLow': 0.05},
        {'type': 'EFFR', 'effectiveDate': '2024-01-02', 'percentRate': 5.33},
    ]}
    result = ny_fed.fetch('EFFR.intraDayLow', None, lambda url: json.dumps(sample).encode())
    assert result['observations'] == [{'observation_date': '2015-01-02', 'value': 0.05, 'status': None}]
