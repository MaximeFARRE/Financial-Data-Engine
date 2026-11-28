import importlib
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
import financial_data as fd
from financial_data.providers import betashares


CSV = (b'Fund,Date,NAV,Distribution,Total Fund Return\n'
       b'BGBL,2023-05-09,50.00,,100.00\n'
       b'BGBL,2023-05-10,49.00,2.00,102.00\n')


def test_total_return_identity_and_reject_changed_source():
    data = betashares.fetch('BGBL', None, lambda _: CSV)
    assert [x['value'] for x in data['observations']] == [100, 102]
    assert len(betashares.fetch('BGBL', '2023-05-10', lambda _: CSV)['observations']) == 1
    with pytest.raises(ValueError, match='different fund'):
        betashares.fetch('NDQ', None, lambda _: CSV)
    with pytest.raises(ValueError, match='CSV'):
        betashares.fetch('BGBL', None, lambda _: b'not a csv')
    today = datetime.now(ZoneInfo('Australia/Sydney')).date().isoformat()
    current = f'Fund,Date,Total Fund Return\nBGBL,{today},100\n'.encode()
    assert betashares.fetch('BGBL', None, lambda _: current)['observations'] == []


def test_register_sync_and_idempotence(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    monkeypatch.setattr(importlib.import_module('financial_data.sync'), '_request', lambda _: CSV)
    fd.init()
    fd.register_betashares_fund('FUND', 'BGBL')
    info = fd.metadata('FUND')
    assert info['currency'] == 'AUD'
    assert info['value_kind'] == 'fund NAV total return index'
    assert info['metadata']['currency_hedged_to_aud'] is False
    assert fd.sync('FUND', full=True)[0]['rows_new'] == 2
    assert fd.sync('FUND', full=True)[0]['rows_ignored'] == 2
    assert list(fd.get('FUND')) == [100, 102]
    fd.register_catalog('BETASHARES_BGBL_TOTAL_RETURN')
    assert fd.metadata('BETASHARES_BGBL_TOTAL_RETURN')['provider_code'] == 'BGBL'
