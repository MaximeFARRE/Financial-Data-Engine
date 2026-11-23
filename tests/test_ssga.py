import importlib
from io import BytesIO

import pytest
from openpyxl import Workbook
import financial_data as fd
from financial_data.providers import ssga

sync_module = importlib.import_module('financial_data.sync')


def workbook(ticker='XLF', name='Fund XLF', value=10.5):
    w = Workbook(); s = w.active; s.title = 'navhist'
    s.append(['Fund Name:', name]); s.append(['Ticker Symbol:', ticker]); s.append([]); s.append(['Date', 'NAV'])
    s.append(['03-Jan-2024', value]); s.append(['02-Jan-2024', 10.0]); s.append([]); s.append(['Footer'])
    out = BytesIO(); w.save(out); return out.getvalue()


def test_nav_identity_and_no_false_adjustment():
    data = ssga.fetch('XLF', None, lambda _: workbook())
    assert [p['close'] for p in data['prices']] == [10.5, 10.0]
    assert data['prices'][0]['adjusted_close'] is None and data['prices'][0]['volume'] is None
    assert len(ssga.fetch('XLF', '2024-01-03', lambda _: workbook())['prices']) == 1
    with pytest.raises(ValueError, match='different ticker'):
        ssga.fetch('XLK', None, lambda _: workbook())
    with pytest.raises(ValueError, match='invalid NAV workbook'):
        ssga.fetch('XLF', None, lambda _: b'not a workbook')
    data = ssga.fetch('XLF', None, lambda _: workbook(value=0))
    assert data['quality']['missing_nav_rows'] == 1 and len(data['prices']) == 1


def test_nav_sync_revision_and_definition_guard(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path)); fd.init()
    state = {'name': 'Fund XLF', 'value': 10.5}
    monkeypatch.setattr(sync_module, '_request', lambda _: workbook(name=state['name'], value=state['value']))
    fd.register_ssga_nav('ETF_NAV', 'XLF')
    assert fd.sync('ETF_NAV', full=True)[0]['rows_new'] == 2
    assert fd.sync('ETF_NAV', full=True)[0]['rows_ignored'] == 2
    state['value'] = 10.6
    assert fd.sync('ETF_NAV', full=True)[0]['rows_modified'] == 1
    state['name'] = 'Different fund'
    assert fd.sync('ETF_NAV', full=True)[0]['status'] == 'error'
    assert fd.get('ETF_NAV').iloc[-1] == 10.6
    info = fd.metadata('ETF_NAV')
    assert info['value_kind'] == 'fund NAV' and info['adjustment'] == 'unadjusted NAV'
