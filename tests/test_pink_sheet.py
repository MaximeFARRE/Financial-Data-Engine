import importlib
from io import BytesIO
from openpyxl import Workbook
import pytest
import financial_data as fd
from financial_data.providers import pink_sheet

sync_module = importlib.import_module('financial_data.sync')
URL = 'https://thedocs.worldbank.org/en/doc/abc-2026/related/CMO-Historical-Data-Monthly.xlsx'


def fixture(flag=False, unit='($/troy oz)', value=2000):
    w=Workbook();s=w.active;s.title='Monthly Prices'
    for _ in range(4):s.append(['description'])
    s.append([None,'Gold']);s.append([None,unit]);s.append(['2024M01',value]);s.append(['2024M02','…'])
    if flag:
        s=w.create_sheet('Mismatch Details')
        for _ in range(4):s.append(['header'])
        s.append(['2024M01','Gold'])
    out=BytesIO();w.save(out);return out.getvalue()


def test_parse_missing_filter_and_source_discrepancy():
    def request(url):return ('<a href="'+URL+'">Monthly</a>').encode() if url==pink_sheet.PAGE else fixture()
    result=pink_sheet.fetch('Gold',None,request)
    assert result['frequency']=='M' and result['unit']=='($/troy oz)'
    assert [r['value'] for r in result['observations']]==[2000,None]
    assert pink_sheet.fetch('Gold','2024-02-01',request)['observations'][0]['value'] is None
    def flagged(url):return ('<a href="'+URL+'">Monthly</a>').encode() if url==pink_sheet.PAGE else fixture(flag=True)
    with pytest.raises(ValueError,match='discrepancy'):pink_sheet.fetch('Gold',None,flagged)
    with pytest.raises(ValueError,match='link'):pink_sheet.fetch('Gold',None,lambda _:b'not a page')


def test_sync_idempotence_revision_and_unit_guard(tmp_path,monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME',str(tmp_path));fd.init()
    state={'unit':'($/troy oz)','value':2000}
    def request(url):return ('<a href="'+URL+'">Monthly</a>').encode() if url==pink_sheet.PAGE else fixture(unit=state['unit'],value=state['value'])
    monkeypatch.setattr(sync_module,'_request',request)
    fd.register_catalog('PINK_GOLD')
    assert fd.sync('PINK_GOLD',full=True)[0]['rows_new']==2
    assert fd.sync('PINK_GOLD',full=True)[0]['rows_ignored']==2
    state['value']=2001
    assert fd.sync('PINK_GOLD',full=True)[0]['rows_modified']==1
    state['unit']='different'
    assert fd.sync('PINK_GOLD',full=True)[0]['status']=='error'
    assert fd.get('PINK_GOLD').iloc[0]==2001


def test_new_catalog_sources_register_without_network(tmp_path,monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME',str(tmp_path));fd.init()
    monkeypatch.setattr(sync_module,'_request',lambda _:pytest.fail('unexpected network'))
    for sid in ('EUROSTAT_UNE_RT_M_FR','FRED_BAMLC0A0CM','PINK_GOLD'):
        fd.register_catalog(sid)
        assert fd.get(sid).empty
