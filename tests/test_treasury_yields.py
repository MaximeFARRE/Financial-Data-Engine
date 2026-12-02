import importlib
from datetime import date
import pytest
import financial_data as fd
from financial_data.providers import treasury_yields

sync_module = importlib.import_module('financial_data.sync')
XML = b'''<feed xmlns="http://www.w3.org/2005/Atom" xmlns:d="http://schemas.microsoft.com/ado/2007/08/dataservices" xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata"><entry><content><m:properties><d:NEW_DATE>2025-01-02T00:00:00</d:NEW_DATE><d:BC_10YEAR>4.50</d:BC_10YEAR><d:BC_2YEAR m:null="true" /></m:properties></content></entry></feed>'''


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    class FixedDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 11, 23)
    monkeypatch.setattr(treasury_yields, 'date', FixedDate)


def test_archive_nulls_and_curve_types():
    archive = b'Date,2 Yr,10 Yr\n12/31/24,N/A,4.38\n12/30/24,4.2,4.2\n'
    urls = []
    def fake_request(url):
        urls.append(url)
        return archive if '.csv' in url else XML.replace(b'2025-01-02', b'2026-01-02') if '2026' in url else XML
    data = treasury_yields.fetch('nominal/10Y', '2024-01-01', fake_request)
    assert any(u.endswith('/daily-treasury-rate-archives/par-yield-curve-rates-2026.xml') for u in urls)
    assert data['observations'][0]['value'] == 4.38
    assert data['unit'] == 'percent per annum'
    with pytest.raises(ValueError):
        treasury_yields.fetch('real/2Y', None, lambda url: b'')


def test_sync_idempotence_and_missing_value(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path)); fd.init()
    fd.register_treasury_yield('UST10', 'nominal/10Y')
    monkeypatch.setattr(sync_module, '_request', lambda url: b'Date,10 Yr\n12/31/24,4.38\n12/30/24,N/A\n' if '.csv' in url else XML.replace(b'2025-01-02', b'2026-01-02') if '2026' in url else XML)
    first = fd.sync('UST10', full=True)[0]
    assert first['status'] == 'success' and first['rows_new'] == 4
    assert fd.sync('UST10', full=True)[0]['rows_ignored'] == 4
    assert fd.get('UST10').isna().sum() == 1
    assert fd.metadata('UST10')['value_kind'] == 'constant maturity par yield'
