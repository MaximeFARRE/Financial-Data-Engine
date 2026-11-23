import importlib
import json
from pathlib import Path

import pytest

import financial_data as fd
from financial_data.providers import eurostat

sync_module = importlib.import_module('financial_data.sync')
DATA = Path(__file__).parent / 'fixtures' / 'eurostat_hicp.json'
CODE = 'prc_hicp_midx?freq=M&unit=I15&coicop=CP00&geo=FR'
DIMS = {'freq': 'M', 'unit': 'I15', 'coicop': 'CP00', 'geo': 'FR'}


def test_sparse_jsonstat_periods_status_and_bounds():
    result = eurostat.fetch(CODE, None, lambda url: DATA.read_bytes())
    assert result['frequency'] == 'M'
    assert result['unit'] == 'Index, 2015=100'
    assert [r['value'] for r in result['observations']] == [121.2, None, 122.65]
    assert result['observations'][2]['status'] == 'p'
    assert eurostat.fetch(CODE, '2024-03-01', lambda url: DATA.read_bytes())['observations'][0]['observation_date'] == '2024-03-01'


def test_reject_ambiguous_dimensions_and_incomplete_values():
    payload = json.loads(DATA.read_text())
    payload['size'][4] = 2
    payload['dimension']['geo']['category']['index']['DE'] = 1
    with pytest.raises(ValueError, match='multiple'):
        eurostat.fetch(CODE, None, lambda _: json.dumps(payload).encode())
    with pytest.raises(ValueError, match='every'):
        eurostat.fetch('prc_hicp_midx?freq=M&unit=I15&geo=FR', None, lambda _: DATA.read_bytes())
    payload = json.loads(DATA.read_text())
    payload['value'] = [1.0]
    with pytest.raises(ValueError, match='Incomplete'):
        eurostat.fetch(CODE, None, lambda _: json.dumps(payload).encode())


def test_sync_revisions_idempotence_and_definition_changes(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    fd.init()
    payload = json.loads(DATA.read_text())
    monkeypatch.setattr(sync_module, '_request', lambda url: json.dumps(payload).encode())
    fd.register_eurostat_series('CPI_FR', 'France CPI', 'prc_hicp_midx', DIMS)
    assert fd.metadata('CPI_FR')['unit'] == 'Index, 2015=100'
    assert fd.sync('CPI_FR', full=True)[0]['rows_new'] == 3
    assert fd.sync('CPI_FR', full=True)[0]['rows_ignored'] == 3
    payload['value']['0'] = 122.0
    assert fd.sync('CPI_FR', full=True)[0]['rows_modified'] == 1
    payload['dimension']['unit']['category']['label']['I15'] = 'Rebased'
    assert fd.sync('CPI_FR', full=True)[0]['status'] == 'error'
    assert fd.get('CPI_FR').iloc[0] == 122.0
