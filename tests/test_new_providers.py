import importlib
import json
from urllib.parse import parse_qs, urlparse

import pytest
import financial_data as fd
from financial_data.providers import bis, eia, insee

sync_module = importlib.import_module('financial_data.sync')


def test_bis_identity_units_and_missing():
    body = b'FREQ,REF_AREA,UNIT_MEASURE,UNIT_MULT,TIME_PERIOD,OBS_VALUE,OBS_STATUS\nM,US,368,0,2020-01,1.5,A\nM,US,368,0,2020-02,,M\n'
    data = bis.fetch('BIS,WS_CBPOL,1.0/M.US', None, lambda _: body)
    assert data['unit'] == '368' and data['observations'][1]['value'] is None
    with pytest.raises(ValueError, match='multiple or unexpected'):
        bis.fetch('BIS,WS_CBPOL,1.0/M.GB', None, lambda _: body)


def test_eia_pagination_unit_and_definition(monkeypatch):
    monkeypatch.setenv('EIA_API_KEY', 'secret')
    def request(url):
        offset = int(parse_qs(urlparse(url).query)['offset'][0])
        return json.dumps({'response': {'total': 2, 'frequency': 'monthly', 'data': [{'period': '2020-01' if offset == 0 else '2020-02', 'value': '3.5', 'units': '$/BBL'}]}, 'request': {'command': '/v2/seriesid/PET.X.M', 'route': 'petroleum/pri/spt', 'params': {'facets': {'series': ['X']}, 'data': ['value']}}}).encode()
    data = eia.fetch('PET.X.M', '2020-02-01', request)
    assert data['frequency'] == 'M' and data['unit'] == '$/BBL'
    assert data['observations'] == [{'observation_date': '2020-02-01', 'value': 3.5, 'status': None}]
    with pytest.raises(ValueError, match='unit changes'):
        eia.fetch('PET.X.M', None, lambda u: request(u).replace(b'$/BBL', b'$/BBL' if 'offset=0' in u else b'other'))


def test_insee_dimensions_status_and_missing():
    code = 'DS_X/OBS_VALUE?FREQ=M&UNIT_MEASURE=IX&GEO=F'
    item = {'dimensions': {'FREQ': 'M', 'UNIT_MEASURE': 'IX', 'GEO': 'F', 'TIME_PERIOD': '2024-01'}, 'measures': {'OBS_VALUE': {'value': None}}, 'attributes': {'OBS_STATUS': 'M'}}
    data = {'identifier': 'DS_X', 'observations': [item], 'paging': {'isLast': True}}
    result = insee.fetch(code, None, lambda _: json.dumps(data).encode())
    assert result['observations'][0]['value'] is None
    assert json.loads(result['observations'][0]['status'])['OBS_STATUS'] == 'M'
    item['dimensions']['GEO'] = 'DE'
    with pytest.raises(ValueError, match='different or multiple'):
        insee.fetch(code, None, lambda _: json.dumps(data).encode())


def test_insee_multiplier_is_an_observation_attribute():
    item = {'dimensions': {'FREQ': 'Q', 'UNIT_MEASURE': 'EUR', 'TIME_PERIOD': '2024-Q1'},
            'measures': {'OBS_VALUE': {'value': 2}}, 'attributes': {'UNIT_MULT': '6'}}
    data = {'identifier': 'DS_X', 'observations': [item], 'paging': {'isLast': True}}
    result = insee.fetch('DS_X/OBS_VALUE?FREQ=Q&UNIT_MEASURE=EUR', None, lambda _: json.dumps(data).encode())
    assert result['observations'][0]['value'] == 2_000_000


def test_bis_sync_incremental_idempotent_and_unit_change(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    fd.init()
    fd.register_series('BIS_US', 'Policy rate', 'bis', 'BIS,WS_CBPOL,1.0/M.US', 'M', '368')
    state = {'unit': '368'}
    def request(url):
        return f'FREQ,REF_AREA,UNIT_MEASURE,UNIT_MULT,TIME_PERIOD,OBS_VALUE,OBS_STATUS\nM,US,{state["unit"]},0,2020-01,1.5,A\n'.encode()
    monkeypatch.setattr(sync_module, '_request', request)
    assert fd.sync('BIS_US', full=True)[0]['rows_new'] == 1
    assert fd.sync('BIS_US')[0]['rows_ignored'] == 1
    state['unit'] = 'OTHER'
    assert fd.sync('BIS_US')[0]['status'] == 'error'
    assert fd.get('BIS_US').iloc[0] == 1.5


def test_catalog_registers_bis_eia_and_world_bank_without_network(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    fd.init()
    monkeypatch.setattr(sync_module, '_request', lambda _: pytest.fail('unexpected network request'))
    for identifier in ('BIS_POLICY_US', 'EIA_PET_RWTC_D', 'WB_USA_NY_GDP_MKTP_CD', 'CBOE_VIX'):
        fd.register_catalog(identifier)
        assert fd.metadata(identifier)['provider_code']
        assert fd.get(identifier).empty
