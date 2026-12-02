"""Offline tests for CFTC COT, Damodaran valuation/ERP, and Cleveland Fed providers."""

from datetime import datetime
from io import BytesIO
import json
import sys

from openpyxl import Workbook
import pytest

import financial_data as fd

sync_mod = sys.modules["financial_data.sync"]


def _xlsx_bytes(sheets: dict[str, list[list]]) -> bytes:
    wb = Workbook()
    first = True
    for name, rows in sheets.items():
        ws = wb.active if first else wb.create_sheet(title=name)
        ws.title = name
        first = False
        for row in rows:
            ws.append(row)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_cftc_cot_tff_and_disagg_shared_http_idempotence_and_no_pit(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    fd.init()

    tff_rows = [
        {
            "cftc_contract_market_code": "13874A",
            "market_and_exchange_names": "E-MINI S&P 500 - CHICAGO MERCANTILE EXCHANGE",
            "report_date_as_yyyy_mm_dd": "2026-11-17T00:00:00.000",
            "open_interest_all": "2000000",
            "lev_money_positions_long": "200000",
            "lev_money_positions_short": "400000",
            "asset_mgr_positions_long": "1100000",
            "asset_mgr_positions_short": "200000",
        },
        {
            "cftc_contract_market_code": "13874A",
            "market_and_exchange_names": "E-MINI S&P 500 - CHICAGO MERCANTILE EXCHANGE",
            "report_date_as_yyyy_mm_dd": "2026-11-24T00:00:00.000",
            "open_interest_all": "0",
            "lev_money_positions_long": "210000",
            "lev_money_positions_short": "410000",
            "asset_mgr_positions_long": "",
            "asset_mgr_positions_short": "210000",
        },
    ]
    disagg_rows = [
        {
            "cftc_contract_market_code": "088691",
            "market_and_exchange_names": "GOLD - COMMODITY EXCHANGE INC.",
            "report_date_as_yyyy_mm_dd": "2026-11-24T00:00:00.000",
            "open_interest_all": "400000",
            "m_money_positions_long_all": "120000",
            "m_money_positions_short_all": "20000",
            "prod_merc_positions_long": "50000",
            "prod_merc_positions_short": "150000",
        },
    ]

    calls = []

    def fake_request(url):
        calls.append(url)
        if "gpe5-46if" in url:
            return json.dumps(tff_rows).encode("utf-8")
        if "72hh-3qpy" in url:
            return json.dumps(disagg_rows).encode("utf-8")
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(sync_mod, "_request", fake_request)

    fd.register_cftc_cot("COT_SP500_LEV_NET", "CFTC E-mini S&P 500 Leveraged Net", "tff/13874A/lev_money_net")
    fd.register_cftc_cot("COT_SP500_LEV_PCT", "CFTC E-mini S&P 500 Leveraged Net % OI", "tff/13874A/lev_money_net_pct_oi")
    fd.register_cftc_cot("COT_SP500_AM_NET", "CFTC E-mini S&P 500 Asset Mgr Net", "tff/13874A/asset_mgr_net")
    fd.register_cftc_cot("COT_GOLD_MM_NET", "CFTC Gold Managed Money Net", "disagg/088691/m_money_net")
    fd.register_cftc_cot("COT_GOLD_MM_PCT", "CFTC Gold Managed Money Net % OI", "disagg/088691/m_money_net_pct_oi")

    res = fd.sync(["COT_SP500_LEV_NET", "COT_SP500_LEV_PCT", "COT_SP500_AM_NET", "COT_GOLD_MM_NET", "COT_GOLD_MM_PCT"], full=True)
    assert all(r["status"] == "success" for r in res)
    # 3 TFF fields on same contract share 1 HTTP call; 2 Disagg fields share 1 HTTP call -> 2 calls total
    assert len(calls) == 2

    lev_net = fd.get("COT_SP500_LEV_NET")
    assert lev_net.loc["2026-11-17"] == -200000.0
    assert lev_net.loc["2026-11-24"] == -200000.0

    lev_pct = fd.get("COT_SP500_LEV_PCT")
    assert lev_pct.loc["2026-11-17"] == pytest.approx(-10.0)
    assert lev_pct.isna().loc["2026-11-24"]  # zero OI must yield NaN, never inf/0

    am_net = fd.get("COT_SP500_AM_NET")
    assert am_net.loc["2026-11-17"] == 900000.0
    assert am_net.isna().loc["2026-11-24"]  # missing long yields NaN

    assert fd.get("COT_GOLD_MM_NET").loc["2026-11-24"] == 100000.0
    assert fd.get("COT_GOLD_MM_PCT").loc["2026-11-24"] == pytest.approx(25.0)

    # Idempotence on repeat sync
    repeat = fd.sync(["COT_SP500_LEV_NET"], full=True)[0]
    assert repeat["rows_new"] == 0 and repeat["rows_modified"] == 0 and repeat["rows_ignored"] == 2

    # No fake PIT: as_of must fail for non-FRED series
    with pytest.raises(ValueError):
        fd.get("COT_SP500_LEV_NET", as_of="2026-11-20")

    # Invalid code rejected at registration
    with pytest.raises(ValueError):
        fd.register_cftc_cot("BAD", "Bad", "unknown/13874A/lev_money_net")


def test_damodaran_workbook_parsing_shared_http_and_revisions(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    fd.init()

    wb_bytes = _xlsx_bytes({
        "Historical Impl Premiums": [
            ["Date updated:", datetime(2026, 1, 5)],
            ["Created by:", "Aswath Damodaran"],
            [],
            ["Year", "Earnings Yield", "Dividend Yield", "Dividends + Buybacks", "Implied ERP (FCFE)"],
            [1960, 0.0534, 0.0341, None, 0.042],
            [2025, 0.0397, 0.0115, 198.98, 0.0423],
            ["Notes:", "footnotes ignored"],
        ]
    })

    calls = []

    def fake_request(url):
        calls.append(url)
        return wb_bytes

    monkeypatch.setattr(sync_mod, "_request", fake_request)

    fd.register_damodaran_series("DAMODARAN_ERP_FCFE", "implied_erp_fcfe")
    fd.register_damodaran_series("DAMODARAN_EARNINGS_YIELD", "earnings_yield")
    fd.register_damodaran_series("DAMODARAN_DIV_BUYBACKS", "sp500_dividends_buybacks")

    res = fd.sync(["DAMODARAN_ERP_FCFE", "DAMODARAN_EARNINGS_YIELD", "DAMODARAN_DIV_BUYBACKS"], full=True)
    assert all(r["status"] == "success" for r in res)
    assert len(calls) == 1  # shared HTTP across all 3 series

    erp = fd.get("DAMODARAN_ERP_FCFE")
    assert list(erp.index.strftime("%Y-%m-%d")) == ["1960-01-01", "2025-01-01"]
    assert erp.loc["2025-01-01"] == pytest.approx(0.0423)

    db = fd.get("DAMODARAN_DIV_BUYBACKS")
    assert db.isna().loc["1960-01-01"]
    assert db.loc["2025-01-01"] == pytest.approx(198.98)

    with pytest.raises(ValueError):
        fd.register_damodaran_series("BAD_DAM", "nonexistent_col")


def test_cleveland_fed_multi_sheet_units_and_shared_http(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    fd.init()

    wb_bytes = _xlsx_bytes({
        "Expected Inflation": [
            ["Model Output Date", " 1 year Expected Inflation", " 10 year Expected Inflation"],
            [datetime(2026, 10, 1), 0.0298, 0.0274],
            [datetime(2026, 11, 1), 0.0304, 0.0267],
        ],
        "Ten-year Expected Chart": [
            ["Model Output Date", "10 year Expected Inflation", "Real Risk Premium", "Inflation Risk Premium"],
            [datetime(2026, 10, 1), 2.7355, 1.3608, 0.4749],
            [datetime(2026, 11, 1), 2.6663, 1.3096, 0.4603],
        ],
        "Real Interest Rate": [
            ["Model Output Date", "Real Rate 1-month", "Real Rate 1-year", "Real Rate 10-year "],
            [datetime(2026, 10, 1), 0.0155, 0.0149, 0.0248],
            [datetime(2026, 11, 1), 0.0108, 0.0111, 0.0226],
        ],
    })

    calls = []

    def fake_request(url):
        calls.append(url)
        return wb_bytes

    monkeypatch.setattr(sync_mod, "_request", fake_request)

    fd.register_cleveland_fed_series("CLEVFED_EXP_INF_1Y", "exp_inf_1y")
    fd.register_cleveland_fed_series("CLEVFED_INF_RP_10Y", "inflation_risk_premium_10y")
    fd.register_cleveland_fed_series("CLEVFED_REAL_RATE_10Y", "real_rate_10y")

    res = fd.sync(["CLEVFED_EXP_INF_1Y", "CLEVFED_INF_RP_10Y", "CLEVFED_REAL_RATE_10Y"], full=True)
    assert all(r["status"] == "success" for r in res)
    assert len(calls) == 1

    assert fd.metadata("CLEVFED_EXP_INF_1Y")["unit"] == "ratio (decimal)"
    assert fd.metadata("CLEVFED_INF_RP_10Y")["unit"] == "percent"
    assert fd.get("CLEVFED_EXP_INF_1Y").loc["2026-11-01"] == pytest.approx(0.0304)
    assert fd.get("CLEVFED_INF_RP_10Y").loc["2026-11-01"] == pytest.approx(0.4603)
    assert fd.get("CLEVFED_REAL_RATE_10Y").loc["2026-11-01"] == pytest.approx(0.0226)

    with pytest.raises(ValueError):
        fd.register_cleveland_fed_series("BAD_CLEV", "unknown_horizon")
