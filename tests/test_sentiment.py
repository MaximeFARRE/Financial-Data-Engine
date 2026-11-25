import importlib
from datetime import datetime
import pytest
import financial_data as fd
from financial_data.providers import cboe, cnn

sync_module = importlib.import_module('financial_data.sync')


def test_cnn_mirror_provenance_and_invalid_score():
    data = b'Date,Fear Greed,Rating\n2011-01-03,68,greed\n2021-02-01,43.4,fear\n'
    result = cnn.fetch('fear_and_greed', None, lambda _: data)
    rows = result['observations']
    assert rows[0]['value'] == 68 and 'compiled' in rows[0]['status']
    assert 'mirror' in rows[1]['status']
    assert result['quality']['mirror_latest_observation'] == '2021-02-01'
    with pytest.raises(ValueError, match='Invalid CNN'):
        cnn.fetch('fear_and_greed', None, lambda _: data.replace(b'68,greed', b'101,greed'))


def test_cboe_archive_overlap_and_ratio_type(monkeypatch):
    legacy = b'DATE,TOTAL,INDEX,EQUITY\n12/31/2003,1.2,1.4,0.8\n'
    mid = b'Trade_date,Call,Put,Total,P/C Ratio\n01/02/2004,100,90,190,0.9\n11/01/2006,100,90,190,0.9\n'
    recent = b'DATE,CALLS,PUTS,TOTAL,P/C Ratio\n11/01/2006,100,80,180,0.8\n10/04/2019,100,70,170,0.7\n'
    def request(url):
        if 'pcratioarchive.csv' in url: return legacy
        if 'totalpcarchive.csv' in url: return mid
        return recent
    monkeypatch.setattr(cboe, 'fetch_put_call_day', lambda *args: {'observation_date': '2026-11-20', 'value': 1.13, 'status': 'Cboe daily statistics'})
    result = cboe.fetch_put_call('TOTAL', None, request)
    assert [r['value'] for r in result['observations']] == [1.2, 0.9, 0.8, 0.7, 1.13]
    assert 'only when collected' in result['quality']['coverage']


def test_cboe_daily_checks_session_date():
    page = b'{"selectedDate":"2026-11-20","optionsData":{"name":"TOTAL PUT/CALL RATIO","value":"1.13"}}'
    assert cboe.fetch_put_call_day('TOTAL', '2026-11-20', lambda _: page)['value'] == 1.13
    assert cboe.fetch_put_call_day('TOTAL', '2026-11-21', lambda _: b'{"selectedDate":"2026-11-21","optionsData":null}') is None
    with pytest.raises(ValueError, match='date'):
        cboe.fetch_put_call_day('TOTAL', '2026-11-19', lambda _: page)


def test_cboe_incremental_sync_catches_up_closed_sessions(monkeypatch):
    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 11, 24, 5, tzinfo=tz)

    monkeypatch.setattr(cboe, 'datetime', FixedDatetime)
    days = []

    def request(url):
        assert '?dt=' in url
        day = url.split('=')[-1]
        days.append(day)
        return ('{"selectedDate":"'+day+'","optionsData":{"name":"TOTAL PUT/CALL RATIO","value":"1.13"}}').encode()

    result = cboe.fetch_put_call('TOTAL', '2026-11-19', request)
    assert days == ['2026-11-19', '2026-11-20', '2026-11-23']
    assert [row['observation_date'] for row in result['observations']] == days


def test_cnn_sync_idempotent_and_failure_atomic(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path)); fd.init(); fd.register_fear_greed()
    monkeypatch.setattr(sync_module, '_request', lambda _: b'Date,Fear Greed,Rating\n2021-02-01,43.4,fear\n')
    assert fd.sync('CNN_FEAR_GREED', full=True)[0]['rows_new'] == 1
    assert fd.sync('CNN_FEAR_GREED', full=True)[0]['rows_ignored'] == 1
    monkeypatch.setattr(sync_module, '_request', lambda _: b'error')
    assert fd.sync('CNN_FEAR_GREED')[0]['status'] == 'error'
    assert fd.get('CNN_FEAR_GREED').iloc[0] == 43.4


def test_backfill_skips_weekends_and_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path)); fd.init()
    fd.register_cboe_put_call('PCR', 'TOTAL')
    urls = []
    def request(url):
        urls.append(url)
        day = url.split('=')[-1]
        return ('{"selectedDate":"'+day+'","optionsData":{"name":"TOTAL PUT/CALL RATIO","value":"1.13"}}').encode()
    monkeypatch.setattr(sync_module, '_request', request)
    assert fd.backfill_cboe_put_call('PCR', '2026-11-19', '2026-11-22')['rows_new'] == 2
    assert fd.backfill_cboe_put_call('PCR', '2026-11-19', '2026-11-22')['rows_ignored'] == 2
    assert len(urls) == 4
