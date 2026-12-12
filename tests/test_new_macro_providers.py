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
