"""Offline tests for Bundesbank, Bank of England, AQR, BIS WS_EER, and Eurostat surveys."""

from io import BytesIO
import importlib
import json

import openpyxl
import pytest

import financial_data as fd
from financial_data.providers import aqr, bis, boe, bundesbank, eurostat

sync_module = importlib.import_module("financial_data.sync")


BBK_CSV = (
    '\ufeff"";BBSSY.D.REN.EUR.A630.000000WT1010.A;BBSSY.D.REN.EUR.A630.000000WT1010.A_FLAGS\n'
    '"";Rendite der jeweils jüngsten Bundesanleihe 10J;\n'
    '2026-12-09;3,15;\n'
    '2026-12-10;.;Kein Wert vorhanden\n'
    '2026-12-11;3,13;\n'
).encode("utf-8")

BOE_CSV = (
    "DATE,IUDMNPY\n"
    "08 Dec 2026,5.0882\n"
    "09 Dec 2026,5.092\n"
).encode("utf-8")


def _make_aqr_xlsx(sheet_name):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name
    ws.append(["AQR Capital Management, LLC"])
    ws.append(["DATE", "USA", "Global", "Europe"])
    ws.append(["09/30/2026", 0.0125, -0.005, 0.008])
    ws.append(["10/31/2026", -0.02, 0.015, None])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_bundesbank_register_sync_and_definition_guard(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    fd.init()
    monkeypatch.setattr(sync_module, "_request", lambda url: BBK_CSV)
    fd.register_bundesbank_series("BBK_BUND_10Y", "German 10Y Bund", "BBSSY/D.REN.EUR.A630.000000WT1010.A")
    res = fd.sync("BBK_BUND_10Y", full=True)[0]
    assert res["status"] == "success" and res["rows_new"] == 3
    s = fd.get("BBK_BUND_10Y")
    assert s.loc["2026-12-09"] == pytest.approx(3.15)
    assert s.loc["2026-12-11"] == pytest.approx(3.13)
    assert pd.isna(s.loc["2026-12-10"]) if "pd" in globals() else s.isna().sum() == 1
    # Guard against unexpected key
    with pytest.raises(ValueError, match="unexpected"):
        bundesbank.fetch("BBSSY/D.REN.EUR.A630.000000WT1010.A", None, lambda url: BBK_CSV.replace(b"WT1010", b"WT0505"))


def test_boe_register_sync_and_html_guard(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    fd.init()
    monkeypatch.setattr(sync_module, "_request", lambda url: BOE_CSV)
    fd.register_boe_series("BOE_GILT_10Y_PAR", "IUDMNPY")
    res = fd.sync("BOE_GILT_10Y_PAR", full=True)[0]
    assert res["status"] == "success" and res["rows_new"] == 2
    s = fd.get("BOE_GILT_10Y_PAR")
    assert s.loc["2026-12-09"] == pytest.approx(5.092)
    # Idempotence
    rep = fd.sync("BOE_GILT_10Y_PAR")[0]
    assert rep["rows_new"] == 0 and rep["rows_ignored"] == 1
    with pytest.raises(ValueError, match="HTML"):
        boe.fetch("IUDMNPY", None, lambda url: b"<html>error</html>")


def test_aqr_shared_http_and_factor_returns(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    fd.init()
    payload = _make_aqr_xlsx("QMJ Factors")
    calls = []
    def fake_request(url):
        calls.append(url)
        return payload
    monkeypatch.setattr(sync_module, "_request", fake_request)
    fd.register_aqr_factor("AQR_QMJ_USA", "qmj/USA")
    fd.register_aqr_factor("AQR_QMJ_GLOBAL", "qmj/Global")
    results = fd.sync(["AQR_QMJ_USA", "AQR_QMJ_GLOBAL"], full=True)
    assert all(r["status"] == "success" for r in results)
    assert len(calls) == 1  # shared_http downloads the workbook only once
    assert fd.get("AQR_QMJ_USA").loc["2026-09-30"] == pytest.approx(0.0125)
    assert fd.get("AQR_QMJ_GLOBAL").loc["2026-10-31"] == pytest.approx(0.015)
    with pytest.raises(ValueError, match="Unsupported AQR"):
        aqr.parse_code("tsmom/USA")


def test_bis_optional_unit_mult_for_ws_eer():
    csv_eer = (
        "FREQ,EER_TYPE,EER_BASKET,REF_AREA,UNIT_MEASURE,TIME_FORMAT,COLLECTION,TITLE_TS,TIME_PERIOD,OBS_VALUE,OBS_STATUS\n"
        "M,R,B,US,882,,A,United States - Real - Broad,2026-10,108.89,A\n"
    ).encode("utf-8")
    out = bis.fetch("BIS,WS_EER,1.0/M.R.B.US", None, lambda url: csv_eer)
    assert out["frequency"] == "M" and out["unit"] == "882"
    assert out["observations"] == [{"observation_date": "2026-10-01", "value": 108.89, "status": "A"}]


def test_eurostat_survey_without_unit_dimension():
    payload = {
        "class": "dataset",
        "version": "2.0",
        "id": ["freq", "indic", "s_adj", "geo", "time"],
        "size": [1, 1, 1, 1, 2],
        "dimension": {
            "freq": {"category": {"index": {"M": 0}}},
            "indic": {"category": {"index": {"BS-ESI-I": 0}, "label": {"BS-ESI-I": "Economic sentiment indicator"}}},
            "s_adj": {"category": {"index": {"SA": 0}}},
            "geo": {"category": {"index": {"EA20": 0}}},
            "time": {"category": {"index": {"2026-10": 0, "2026-11": 1}}},
        },
        "value": {"0": 96.2, "1": 95.8},
    }
    out = eurostat.fetch(
        "ei_bssi_m_r2?freq=M&geo=EA20&indic=BS-ESI-I&s_adj=SA",
        None,
        lambda url: json.dumps(payload).encode("utf-8"),
    )
    assert out["frequency"] == "M"
    assert out["unit"] == "Economic sentiment indicator"
    assert out["observations"][-1] == {"observation_date": "2026-11-01", "value": 95.8, "status": None}


class _FakeSheet:
    def __init__(self, rows, types=None):
        self._rows = rows
        self._types = types or {}
        self.nrows = len(rows)
        self.ncols = max((len(r) for r in rows), default=0)

    def cell_value(self, r, c):
        return self._rows[r][c] if c < len(self._rows[r]) else ""

    def cell_type(self, r, c):
        return self._types.get((r, c), 1)


class _FakeBook:
    def __init__(self, sheets):
        self._sheets = sheets
        self.datemode = 0

    def sheet_names(self):
        return list(self._sheets)

    def sheet_by_name(self, name):
        return self._sheets[name]

    def sheet_by_index(self, idx):
        return list(self._sheets.values())[idx]


def test_shiller_register_sync_and_shared_http(tmp_path, monkeypatch):
    from financial_data.providers import shiller
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    fd.init()
    sheet = _FakeSheet([
        ["", "", "", "", ""],
        ["", "", "", "", ""],
        ["", "", "", "", ""],
        ["", "", "", "", ""],
        ["", "", "", "", ""],
        ["", "", "", "", ""],
        ["", "", "Earnings Ratio", "Earnings Ratio", ""],
        ["Date", "S&P Comp. P", "P/E10 or CAPE", "TR P/E10 or TR CAPE", "Excess CAPE Yield"],
        [2026.1, 7726.69, 40.27, 43.0, 0.0091],
        [2026.11, 7390.20, 38.37, 40.8, 0.0096],
        ["", "Footnote", "", "", ""],
    ])
    monkeypatch.setattr(shiller.xlrd, "open_workbook", lambda file_contents: _FakeBook({"Data": sheet}))
    calls = []
    def fake_req(url):
        calls.append(url)
        if "shillerdata.com" in url:
            return b'<a href="//img1.wsimg.com/downloads/ie_data.xls?ver=123">Download</a>'
        return b"FAKE_XLS"
    monkeypatch.setattr(sync_module, "_request", fake_req)
    fd.register_shiller_series("SHILLER_CAPE", "cape")
    fd.register_shiller_series("SHILLER_ECY", "excess_cape_yield")
    results = fd.sync(["SHILLER_CAPE", "SHILLER_ECY"], full=True)
    assert all(r["status"] == "success" for r in results)
    assert len(calls) == 2  # 1 landing page + 1 xls shared across both series
    cape = fd.get("SHILLER_CAPE")
    assert cape.loc["2026-10-01"] == pytest.approx(40.27)
    assert cape.loc["2026-11-01"] == pytest.approx(38.37)
    assert fd.get("SHILLER_ECY").loc["2026-11-01"] == pytest.approx(0.0096)


def test_gpr_monthly_and_daily_sync_with_shared_http(tmp_path, monkeypatch):
    import xlrd as _xlrd
    from financial_data.providers import gpr
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    fd.init()
    monthly_sheet = _FakeSheet(
        [
            ["month", "GPR", "GPRH"],
            [1.0, "", 87.93],          # 1900-01-01 (Excel 1900 ambiguous serial < 61)
            [46327.0, 119.04, 104.63],  # 2026-11-01 in Excel serial date (1900 system)
        ],
        types={(1, 0): _xlrd.XL_CELL_DATE, (2, 0): _xlrd.XL_CELL_DATE},
    )
    daily_sheet = _FakeSheet([
        ["DAY", "GPRD", "GPRD_ACT", "GPRD_THREAT", "GPRD_MA30"],
        ["20261206", 128.46, 164.66, 91.56, 135.28],
        ["20261207", 167.10, 254.78, 114.43, 138.67],
    ])
    def fake_open(file_contents):
        return _FakeBook({"Sheet1": daily_sheet if file_contents == b"DAILY" else monthly_sheet})
    monkeypatch.setattr(gpr.xlrd, "open_workbook", fake_open)
    calls = []
    def fake_req(url):
        calls.append(url)
        return b"DAILY" if "daily" in url else b"MONTHLY"
    monkeypatch.setattr(sync_module, "_request", fake_req)
    fd.register_gpr_series("GPR_MONTHLY", "gpr")
    fd.register_gpr_series("GPR_HISTORICAL", "gprh")
    fd.register_gpr_series("GPR_DAILY", "gprd")
    results = fd.sync(["GPR_MONTHLY", "GPR_HISTORICAL", "GPR_DAILY"], full=True)
    assert all(r["status"] == "success" for r in results)
    assert len(calls) == 2  # 1 monthly xls + 1 daily xls shared
    assert fd.get("GPR_MONTHLY").loc["2026-11-01"] == pytest.approx(119.04)
    assert fd.get("GPR_HISTORICAL").loc["1900-01-01"] == pytest.approx(87.93)
    assert fd.get("GPR_DAILY").loc["2026-12-07"] == pytest.approx(167.10)


def test_ny_fed_gscpi_supports_xlsx_and_xls(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    fd.init()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "GSCPI Monthly Data"
    ws.append(["Date", "GSCPI"])
    ws.append(["31-Oct-2026", 1.2423])
    ws.append(["30-Nov-2026", 1.0787])
    buf = BytesIO()
    wb.save(buf)
    monkeypatch.setattr(sync_module, "_request", lambda url: buf.getvalue())
    fd.register_ny_fed_gscpi("NYFED_GSCPI")
    res = fd.sync("NYFED_GSCPI", full=True)[0]
    assert res["status"] == "success" and res["rows_new"] == 2
    assert fd.get("NYFED_GSCPI").loc["2026-11-30"] == pytest.approx(1.0787)


def test_cboe_skew_vix6m_vix1d_and_stoxx_vstoxx(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    fd.init()
    def fake_req(url):
        if "SKEW_History.csv" in url:
            return b"DATE,SKEW\n12/10/2026,139.5\n12/11/2026,140.92\n"
        if "VIX6M_History.csv" in url:
            return b"DATE,OPEN,HIGH,LOW,CLOSE\n12/11/2026,25.6,25.8,24.4,24.89\n"
        if "VIX1D_History.csv" in url:
            return b"DATE,OPEN,HIGH,LOW,CLOSE\n12/11/2026,21.0,24.8,18.6,24.0\n"
        if "h_v2tx.txt" in url:
            return b"Date;Symbol;Indexvalue\n10.12.2026;V2TX;18.742\n11.12.2026;V2TX;19.3744\n"
        raise AssertionError(url)
    monkeypatch.setattr(sync_module, "_request", fake_req)
    fd.register_cboe_series("CBOE_SKEW", "SKEW")
    fd.register_cboe_series("CBOE_VIX6M", "VIX6M")
    fd.register_cboe_series("CBOE_VIX1D", "VIX1D")
    fd.register_stoxx_index("STOXX_VSTOXX", "v2tx")
    results = fd.sync(["CBOE_SKEW", "CBOE_VIX6M", "CBOE_VIX1D", "STOXX_VSTOXX"], full=True)
    assert all(r["status"] == "success" for r in results)
    assert fd.get("CBOE_SKEW").loc["2026-12-11"] == pytest.approx(140.92)
    assert fd.get("CBOE_VIX6M").loc["2026-12-11"] == pytest.approx(24.89)
    assert fd.get("STOXX_VSTOXX").loc["2026-12-11"] == pytest.approx(19.3744)
    assert fd.metadata("STOXX_VSTOXX")["value_kind"] == "implied volatility index"


def test_ny_fed_acm_and_japan_mof_jgb_with_shared_http(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    fd.init()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "ACM Daily"
    ws.append(["DATE", "ACMTP02", "ACMTP05", "ACMTP10"])
    ws.append(["09-Dec-2026", 0.06, 0.25, 0.62])
    ws.append(["10-Dec-2026", 0.073, 0.27, 0.65])
    acm_buf = BytesIO()
    wb.save(acm_buf)

    jgb_hist = b"Interest Rate,,,(Unit : %)\nDate,2Y,10Y\n2026/11/30,1.804,2.71\n"
    jgb_curr = b"Interest Rate (Dec 2026),,,(Unit : %)\nDate,2Y,10Y\n2026/12/1,1.81,2.724\n"

    calls = []
    def fake_req(url):
        calls.append(url)
        if "ACMTermPremium" in url:
            return acm_buf.getvalue()
        if "jgbcme_all.csv" in url:
            return jgb_hist
        if "jgbcme.csv" in url:
            return jgb_curr
        raise AssertionError(url)

    monkeypatch.setattr(sync_module, "_request", fake_req)
    fd.register_ny_fed_acm("NYFED_ACM_TP_2Y", "ACMTP02")
    fd.register_ny_fed_acm("NYFED_ACM_TP_10Y", "ACMTP10")
    fd.register_japan_jgb("JGB_2Y", "2Y")
    fd.register_japan_jgb("JGB_10Y", "10Y")
    results = fd.sync(["NYFED_ACM_TP_2Y", "NYFED_ACM_TP_10Y", "JGB_2Y", "JGB_10Y"], full=True)
    assert all(r["status"] == "success" for r in results)
    assert sum("ACMTermPremium" in u for u in calls) == 1
    assert sum("jgbcme.csv" in u for u in calls) == 1
    assert fd.get("NYFED_ACM_TP_10Y").loc["2026-12-10"] == pytest.approx(0.65)
    assert fd.get("JGB_10Y").loc["2026-11-30"] == pytest.approx(2.71)
    assert fd.get("JGB_10Y").loc["2026-12-01"] == pytest.approx(2.724)


