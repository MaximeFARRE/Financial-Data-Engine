"""SEC EDGAR XBRL company concept fundamentals with explicit period filtering and filing dates."""

from datetime import date
import json
import math
import re

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
CONCEPT_BASE = "https://data.sec.gov/api/xbrl/companyconcept/"

TAXONOMIES = ("us-gaap", "ifrs-full", "dei")
ANNUAL_FORMS = {"10-K", "10-K/A", "20-F", "20-F/A"}
QUARTERLY_DURATION_FORMS = {"10-Q", "10-Q/A"}
QUARTERLY_INSTANT_FORMS = {"10-Q", "10-Q/A", "10-K", "10-K/A", "20-F", "20-F/A"}


def parse_code(code):
    parts = code.split("/") if isinstance(code, str) else []
    if len(parts) != 5:
        raise ValueError("SEC EDGAR code must be cik10/taxonomy/concept/unit/period")
    cik, taxonomy, concept, unit, period = parts
    if not re.fullmatch(r"\d{10}", cik):
        raise ValueError("SEC EDGAR CIK must be a 10-digit zero-padded string")
    if taxonomy not in TAXONOMIES:
        raise ValueError("SEC EDGAR taxonomy must be one of: " + ", ".join(TAXONOMIES))
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", concept):
        raise ValueError("Invalid SEC EDGAR XBRL concept name")
    if not unit or not unit.strip():
        raise ValueError("SEC EDGAR unit is required")
    if period not in ("annual", "quarterly"):
        raise ValueError("SEC EDGAR period must be annual or quarterly")
    frequency = "A" if period == "annual" else "Q"
    return cik, taxonomy, concept, unit, period, frequency


def lookup_cik(ticker, request):
    """Resolve a US stock ticker to its 10-digit SEC CIK and entity title."""
    if not isinstance(ticker, str) or not ticker.strip():
        raise ValueError("A ticker symbol is required")
    target = ticker.strip().upper()
    data = json.loads(request(TICKERS_URL).decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Invalid SEC company tickers payload")
    matches = [
        (str(item["cik_str"]).zfill(10), str(item.get("title", "")).strip())
        for item in data.values()
        if isinstance(item, dict) and str(item.get("ticker", "")).upper() == target
    ]
    if not matches:
        raise LookupError(f"Ticker not found in SEC EDGAR registry: {target}")
    if len(matches) > 1:
        raise ValueError(f"Ambiguous SEC EDGAR ticker: {target}")
    return matches[0]


def fetch(code, start, request):
    cik, taxonomy, concept, unit, period, frequency = parse_code(code)
    url = f"{CONCEPT_BASE}CIK{cik}/{taxonomy}/{concept}.json"
    payload = json.loads(request(url).decode("utf-8"))
    if not isinstance(payload, dict) or str(payload.get("cik", "")).zfill(10) != cik:
        raise ValueError("SEC EDGAR returned an unexpected company CIK")
    if payload.get("tag") != concept or payload.get("taxonomy") != taxonomy:
        raise ValueError("SEC EDGAR returned a different taxonomy or concept")

    units = payload.get("units") or {}
    facts = units.get(unit)
    if not isinstance(facts, list) or not facts:
        raise ValueError(f"SEC EDGAR unit {unit!r} not found for {concept}")

    # Determine latest filed fact per period end date, separating duration vs instant cleanly.
    selected = {}
    kinds_seen = set()
    for fact in facts:
        if not isinstance(fact, dict):
            continue
        form = fact.get("form")
        end_str = fact.get("end")
        filed_str = fact.get("filed")
        raw_val = fact.get("val")
        if not isinstance(end_str, str) or not isinstance(filed_str, str):
            continue
        end_day = date.fromisoformat(end_str)
        date.fromisoformat(filed_str)
        has_start = bool(fact.get("start"))
        if has_start:
            if period == "annual":
                if form not in ANNUAL_FORMS:
                    continue
                days = (end_day - date.fromisoformat(fact["start"])).days
                if not 330 <= days <= 395:
                    continue
            else:
                if form not in QUARTERLY_DURATION_FORMS:
                    continue
                days = (end_day - date.fromisoformat(fact["start"])).days
                if not 70 <= days <= 110:
                    continue
            kinds_seen.add("duration")
        else:
            allowed = ANNUAL_FORMS if period == "annual" else QUARTERLY_INSTANT_FORMS
            if form not in allowed:
                continue
            kinds_seen.add("instant")

        if isinstance(raw_val, bool) or not isinstance(raw_val, (int, float)) or not math.isfinite(raw_val):
            raise ValueError(f"Invalid SEC EDGAR numeric value on {end_str}")

        order_key = (filed_str, str(fact.get("accn") or ""))
        prev = selected.get(end_str)
        if prev is None or order_key > prev[0]:
            fp = fact.get("fp") or ""
            status = f"{form}:{fp}" if fp else form
            selected[end_str] = (order_key, float(raw_val), filed_str, status)

    if len(kinds_seen) > 1:
        raise ValueError("SEC EDGAR concept mixes duration and instant facts")

    observations = []
    for day in sorted(selected):
        if start and day < start:
            continue
        _, value, filed_str, status = selected[day]
        observations.append({
            "observation_date": day,
            "value": value,
            "status": status,
            "vintage_date": filed_str,
        })

    if not observations and not start:
        raise ValueError("SEC EDGAR returned no matching facts for requested period")

    return {
        "frequency": frequency,
        "unit": unit,
        "entity_name": payload.get("entityName"),
        "label": payload.get("label"),
        "fact_kind": next(iter(kinds_seen), "unknown"),
        "observations": observations,
    }
