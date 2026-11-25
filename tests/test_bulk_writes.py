import pytest

import financial_data as fd
from financial_data import database


def test_bulk_sync_counts_revisions_and_atomicity(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    fd.init()
    database.write_series(dict(series_id='A', name='A', kind='macro', provider='test', provider_code='A'))
    def row(day, value, fetched='2024-03-01T00:00:00Z'):
        return dict(series_id='A', observation_date=day, value=value, fetched_at=fetched)
    log = dict(series_id='A', provider='test', started_at='2024-03-01T00:00:00Z',
               finished_at='2024-03-01T00:00:01Z', status='success')
    old = [row('2024-01-01', 1), row('2024-02-01', None)]
    assert database.write_sync(old, log) == dict(rows_new=2, rows_modified=0, rows_ignored=0)
    new = [row('2024-01-01', 2, '2024-04-01T00:00:00Z'),
           row('2024-02-01', None, '2024-04-01T00:00:00Z'),
           row('2024-03-01', 3, '2024-04-01T00:00:00Z')]
    assert database.write_sync(new, log) == dict(rows_new=1, rows_modified=1, rows_ignored=1)
    with pytest.raises(ValueError, match='later fetched_at'):
        database.write_sync([row('2024-01-01', 5), row('2024-04-01', 4)], log)
    with database.connect() as con:
        assert con.execute('select count(*) from observations').fetchone()[0] == 4
        assert con.execute('select count(*) from sync_logs').fetchone()[0] == 2
