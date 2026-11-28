"""Daily Fama/French factors and value-weighted size/book-to-market portfolios."""

import csv
from datetime import datetime
from io import BytesIO, StringIO
import re
from zipfile import ZipFile, BadZipFile

FILES = {
    'F-F_Research_Data_Factors_daily': ('Mkt-RF', 'SMB', 'HML', 'RF'),
    'F-F_Research_Data_5_Factors_2x3_daily': ('Mkt-RF', 'SMB', 'HML', 'RMW', 'CMA', 'RF'),
    'F-F_Momentum_Factor_daily': ('Mom',),
    'Developed_5_Factors_Daily': ('Mkt-RF', 'SMB', 'HML', 'RMW', 'CMA', 'RF'),
    'Europe_5_Factors_Daily': ('Mkt-RF', 'SMB', 'HML', 'RMW', 'CMA', 'RF'),
    'Developed_Mom_Factor_Daily': ('WML',),
    'Europe_Mom_Factor_Daily': ('WML',),
    '6_Portfolios_2x3_daily': ('SMALL LoBM', 'ME1 BM2', 'SMALL HiBM', 'BIG LoBM', 'ME2 BM2', 'BIG HiBM'),
    'Developed_6_Portfolios_ME_BE-ME_daily': ('SMALL LoBM', 'ME1 BM2', 'SMALL HiBM', 'BIG LoBM', 'ME2 BM2', 'BIG HiBM'),
    'Europe_6_Portfolios_ME_BE-ME_daily': ('SMALL LoBM', 'ME1 BM2', 'SMALL HiBM', 'BIG LoBM', 'ME2 BM2', 'BIG HiBM'),
    'Developed_ex_US_6_Portfolios_ME_BE-ME_daily': ('SMALL LoBM', 'ME1 BM2', 'SMALL HiBM', 'BIG LoBM', 'ME2 BM2', 'BIG HiBM'),
    'Japan_6_Portfolios_ME_BE-ME_daily': ('SMALL LoBM', 'ME1 BM2', 'SMALL HiBM', 'BIG LoBM', 'ME2 BM2', 'BIG HiBM'),
    'Asia_Pacific_ex_Japan_6_Portfolios_ME_BE-ME_daily': ('SMALL LoBM', 'ME1 BM2', 'SMALL HiBM', 'BIG LoBM', 'ME2 BM2', 'BIG HiBM'),
    '12_Industry_Portfolios_daily': ('NoDur', 'Durbl', 'Manuf', 'Enrgy', 'Chems', 'BusEq', 'Telcm', 'Utils', 'Shops', 'Hlth', 'Money', 'Other'),
}


def fetch(code, start, request):
    filename, sep, column = code.partition('/')
    if not sep or filename not in FILES or column not in FILES[filename]:
        raise ValueError('Unsupported French data file or column')
    url = 'https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/' + filename + '_CSV.zip'
    try:
        with ZipFile(BytesIO(request(url))) as archive:
            names = archive.namelist()
            if len(names) != 1 or not names[0].lower().endswith('.csv') or archive.getinfo(names[0]).file_size > 20_000_000:
                raise ValueError('Invalid French data archive')
            content = archive.read(names[0]).decode('latin-1')
    except BadZipFile:
        raise ValueError('Invalid French data archive') from None
    rows, index, started = [], None, False
    portfolio = 'Portfolios' in filename
    value_weighted = not portfolio
    for row in csv.reader(StringIO(content)):
        row = [cell.strip() for cell in row]
        if index is None:
            if portfolio and row and 'weighted returns' in row[0].lower():
                value_weighted = row[0].lower() == 'average value weighted returns -- daily'
            if value_weighted and row and row[0] == '' and tuple(row[1:]) == FILES[filename]:
                index = row.index(column)
            continue
        if not row or not re.fullmatch(r'\d{8}', row[0]):
            if started:
                break
            continue
        started = True
        if len(row) != len(FILES[filename]) + 1:
            raise ValueError('Incomplete French data row')
        day = datetime.strptime(row[0], '%Y%m%d').date().isoformat()
        value = float(row[index])
        if value in (-99.99, -999.0):
            value = None
        if not start or day >= start:
            rows.append({'observation_date': day, 'value': value, 'status': None})
    if index is None or not started:
        raise ValueError('French daily table is missing or changed')
    return {'frequency': 'D', 'unit': 'percent daily return', 'observations': rows}
