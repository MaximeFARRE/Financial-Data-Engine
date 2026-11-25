import importlib
import pytest
import financial_data as fd
from financial_data.providers import euronext

CSV = '''"Historical Data"
"From 01/01/2024 to 03/01/2024"
QS0011131834
Date;Open;High;Low;Last;Close;Volume
03/05/2024;103;104;102;103;103;0
02/01/2024;100;101;99;100;100;0
'''.encode()


def test_total_return_sync_and_guard(tmp_path, monkeypatch):
    monkeypatch.setenv('FINANCIAL_DATA_HOME', str(tmp_path))
    monkeypatch.setattr(importlib.import_module('financial_data.sync'), '_request', lambda url: CSV)
    fd.init()
    fd.register_euronext_index('CAC_GR', 'QS0011131834-XPAR')
    assert fd.sync('CAC_GR', full=True)[0]['rows_new'] == 2
    assert fd.sync('CAC_GR', full=True)[0]['rows_ignored'] == 2
    assert fd.sync('CAC_GR')[0]['rows_new'] == 0
    assert fd.metadata('CAC_GR')['adjustment'] == 'gross total return'
    assert list(fd.get('CAC_GR')) == [100, 103]
    with pytest.raises(ValueError, match='gap'):
        euronext.fetch('QS0011131834-XPAR', '2023-01-01', lambda url: CSV)
    with pytest.raises(ValueError, match='unexpected instrument'):
        euronext.fetch('QS0011131826-XPAR', None, lambda url: CSV)
