"""CFTC Commitments of Traders (COT) weekly futures positioning via Socrata REST JSON."""

from datetime import date
import json
import math
import re
from urllib.parse import urlencode

BASE = "https://publicreporting.cftc.gov/resource/"

DATASETS = {
    "tff": "gpe5-46if",     # Traders in Financial Futures (Futures Only)
    "disagg": "72hh-3qpy",  # Disaggregated Commodities (Futures Only)
}

FIELDS = {
    "tff": {
        "open_interest": ("contracts", "open interest", ("open_interest_all",)),
        "lev_money_long": ("contracts", "leveraged money long positions", ("lev_money_positions_long",)),
        "lev_money_short": ("contracts", "leveraged money short positions", ("lev_money_positions_short",)),
        "lev_money_net": ("contracts", "leveraged money net positions", ("lev_money_positions_long", "lev_money_positions_short")),
        "lev_money_net_pct_oi": ("percent of open interest", "leveraged money net % of open interest", ("lev_money_positions_long", "lev_money_positions_short", "open_interest_all")),
        "asset_mgr_long": ("contracts", "asset manager long positions", ("asset_mgr_positions_long",)),
        "asset_mgr_short": ("contracts", "asset manager short positions", ("asset_mgr_positions_short",)),
        "asset_mgr_net": ("contracts", "asset manager net positions", ("asset_mgr_positions_long", "asset_mgr_positions_short")),
        "asset_mgr_net_pct_oi": ("percent of open interest", "asset manager net % of open interest", ("asset_mgr_positions_long", "asset_mgr_positions_short", "open_interest_all")),
        "dealer_net": ("contracts", "dealer intermediary net positions", ("dealer_positions_long_all", "dealer_positions_short_all")),
    },
    "disagg": {
        "open_interest": ("contracts", "open interest", ("open_interest_all",)),
        "m_money_long": ("contracts", "managed money long positions", ("m_money_positions_long_all",)),
        "m_money_short": ("contracts", "managed money short positions", ("m_money_positions_short_all",)),
        "m_money_net": ("contracts", "managed money net positions", ("m_money_positions_long_all", "m_money_positions_short_all")),
        "m_money_net_pct_oi": ("percent of open interest", "managed money net % of open interest", ("m_money_positions_long_all", "m_money_positions_short_all", "open_interest_all")),
        "prod_merc_long": ("contracts", "producer/merchant long positions", ("prod_merc_positions_long",)),
        "prod_merc_short": ("contracts", "producer/merchant short positions", ("prod_merc_positions_short",)),
        "prod_merc_net": ("contracts", "producer/merchant net positions", ("prod_merc_positions_long", "prod_merc_positions_short")),
    },
}


def parse_code(code):
    parts = code.split("/") if isinstance(code, str) else []
    if len(parts) != 3:
        raise ValueError("CFTC code must be dataset/contract_code/field")
    dataset, contract, field = parts
    if dataset not in DATASETS:
        raise ValueError("Unsupported CFTC dataset; use tff or disagg")
    if not re.fullmatch(r"[A-Za-z0-9]+", contract):
        raise ValueError("Invalid CFTC contract market code")
    if field not in FIELDS[dataset]:
        raise ValueError("Unsupported CFTC positioning field for dataset")
    unit, value_kind, columns = FIELDS[dataset][field]
    return dataset, contract, field, unit, value_kind, columns


def _num(row, key):
    raw = row.get(key)
    if raw is None or raw == "":
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise ValueError(f"Invalid CFTC numeric value for {key}") from None
    if not math.isfinite(value):
        raise ValueError(f"Non-finite CFTC value for {key}")
    return value


def _extract_value(row, columns):
    if len(columns) == 1:
        return _num(row, columns[0])
    long_v, short_v = _num(row, columns[0]), _num(row, columns[1])
    if long_v is None or short_v is None:
        return None
    net = long_v - short_v
    if len(columns) == 2:
        return net
    oi = _num(row, columns[2])
    if oi is None or oi == 0:
        return None
    return 100.0 * net / oi


def fetch(code, start, request):
    dataset, contract, _, unit, _, columns = parse_code(code)
    resource = DATASETS[dataset]
    rows = []
    offset = 0
    page_size = 5000
    while True:
        params = {
            "cftc_contract_market_code": contract,
            "$order": "report_date_as_yyyy_mm_dd ASC",
            "$limit": page_size,
            "$offset": offset,
        }
        url = f"{BASE}{resource}.json?{urlencode(params)}"
        batch = json.loads(request(url).decode("utf-8"))
        if not isinstance(batch, list):
            raise ValueError("Invalid CFTC Socrata JSON response")
        rows.extend(batch)
        if len(batch) < page_size:
            break
        offset += page_size

    if not rows:
        raise ValueError("CFTC returned no observations for contract")

    observations = []
    market_name = None
    for row in rows:
        if row.get("cftc_contract_market_code") != contract:
            raise ValueError("CFTC returned a different contract code")
        raw_date = row.get("report_date_as_yyyy_mm_dd")
        if not isinstance(raw_date, str) or len(raw_date) < 10:
            raise ValueError("Missing CFTC report date")
        day = raw_date[:10]
        date.fromisoformat(day)
        if row.get("market_and_exchange_names"):
            market_name = row["market_and_exchange_names"].strip()
        if start and day < start:
            continue
        observations.append({"observation_date": day, "value": _extract_value(row, columns), "status": None})

    if not observations and not start:
        raise ValueError("CFTC positioning series is empty")
    return {
        "frequency": "W",
        "unit": unit,
        "market_name": market_name,
        "observations": observations,
    }
