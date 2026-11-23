import importlib
from io import BytesIO
from zipfile import ZipFile

import pytest
import financial_data as fd
from financial_data.providers import ken_french

sync_module = importlib.import_module('financial_data.sync')


def zipped(text):
    output = BytesIO()
    with ZipFile(output, 'w') as archive:
        archive.writestr('sample.csv', text)
    return output.getvalue()


def test_value_weight_table_missing_values_and_no_lookahead_dates():
    body = zipped('Average Value Weighted Returns -- Daily\n,SMALL LoBM,ME1 BM2,SMALL HiBM,BIG LoBM,ME2 BM2,BIG HiBM\n20200102,1,2,-99.99,4,5,6\n20200103,1,2,3,4,5,6\n\nAverage Equal Weighted Returns -- Daily\n,SMALL LoBM,ME1 BM2,SMALL HiBM,BIG LoBM,ME2 BM2,BIG HiBM\n20200102,9,9,9,9,9,9\n')
    code = '6_Portfolios_2x3_daily/SMALL HiBM'
    result = ken_french.fetch(code, None, lambda _: body)
    assert [row['value'] for row in result['observations']] == [None, 3]
    assert ken_french.fetch(code, '2020-01-03', lambda _: body)['observations'][0]['value'] == 3
    with pytest.raises(ValueError):
        ken_french.fetch('6_Portfolios_2x3_daily/unknown', None, lambda _: body)
    equal_only = zipped('Average Equal Weighted Returns -- Daily\n,SMALL LoBM,ME1 BM2,SMALL HiBM,BIG LoBM,ME2 BM2,BIG HiBM\n20200102,1,2,3,4,5,6\n')
    with pytest.raises(ValueError, match='missing or changed'):
        ken_french.fetch(code, None, lambda _: equal_only)


def test_sync_idempotence_correction_and_source_failure(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path)); fd.init()
    fd.register_french_series('VALUE', 'F-F_Research_Data_Factors_daily/HML')
    state = {'value': '0.2'}
    def request(url):
        return zipped(',Mkt-RF,SMB,HML,RF\n20200102,1,2,' + state['value'] + ',0.01\n')
    monkeypatch.setattr(sync_module, '_request', request)
    assert fd.sync('VALUE', full=True)[0]['rows_new'] == 1
    assert fd.sync('VALUE', full=True)[0]['rows_ignored'] == 1
    state['value'] = '0.4'
    assert fd.sync('VALUE', full=True)[0]['rows_modified'] == 1
    monkeypatch.setattr(sync_module, '_request', lambda _: b'not zip')
    assert fd.sync('VALUE')[0]['status'] == 'error'
    assert fd.get('VALUE').iloc[0] == .4
    assert fd.metadata('VALUE')['value_kind'] == 'long-short factor daily return'
