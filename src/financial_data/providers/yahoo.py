"""Daily market prices, adjusted close, dividends and splits via Yahoo Finance chart API."""

from datetime import date, datetime, timezone
import json
import math
import time
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo


def _clean_float(value):
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def fetch(code, start, request):
    """Fetch daily OHLCV, adjusted close, dividends and splits for one Yahoo symbol."""
    if not isinstance(code, str) or not code.strip() or any(ch.isspace() for ch in code):
        raise ValueError("Invalid Yahoo Finance ticker")
    code = code.strip()
    now = int(time.time())
    if start:
        start_day = date.fromisoformat(start)
        period1 = max(0, int(datetime(start_day.year, start_day.month, start_day.day, tzinfo=timezone.utc).timestamp()) - 86400)
    else:
        period1 = 0
    params = urlencode({"period1": period1, "period2": now + 86400, "interval": "1d", "events": "div,split"})
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(code, safe='^.')}?{params}"
    payload = json.loads(request(url))
    chart = payload.get("chart") or {}
    if chart.get("error"):
        desc = chart["error"].get("description") or chart["error"].get("code") or "unknown error"
        raise ValueError(f"Yahoo Finance error: {desc}")
    results = chart.get("result") or []
    if len(results) != 1:
        raise ValueError("Unexpected Yahoo Finance response")
    res = results[0]
    meta = res.get("meta") or {}
    tz_name = meta.get("exchangeTimezoneName") or "UTC"
    tz = ZoneInfo(tz_name)
    currency = meta.get("currency")
    instrument_type = meta.get("instrumentType") or "EQUITY"

    # Exclude an active intraday bar before the exchange regular close.
    regular_end = (meta.get("currentTradingPeriod") or {}).get("regular", {}).get("end")
    active_day = None
    if isinstance(regular_end, (int, float)) and now < regular_end:
        active_day = datetime.fromtimestamp(regular_end, tz=tz).date().isoformat()

    timestamps = res.get("timestamp") or []
    quote_block = (res.get("indicators") or {}).get("quote", [{}])[0] or {}
    adj_list = ((res.get("indicators") or {}).get("adjclose") or [{}])[0].get("adjclose") or []
    opens = quote_block.get("open") or []
    highs = quote_block.get("high") or []
    lows = quote_block.get("low") or []
    closes = quote_block.get("close") or []
    volumes = quote_block.get("volume") or []

    by_day = {}
    for idx, ts in enumerate(timestamps):
        day = datetime.fromtimestamp(ts, tz=tz).date().isoformat()
        if active_day and day == active_day:
            continue
        if start and day < start:
            continue
        close_val = _clean_float(closes[idx]) if idx < len(closes) else None
        if close_val is None:
            continue
        open_val = _clean_float(opens[idx]) if idx < len(opens) else None
        high_val = _clean_float(highs[idx]) if idx < len(highs) else None
        low_val = _clean_float(lows[idx]) if idx < len(lows) else None
        if close_val > 0 and open_val == 0 and high_val == 0 and low_val == 0:
            open_val = high_val = low_val = None
        adj_val = _clean_float(adj_list[idx]) if idx < len(adj_list) else None
        by_day[day] = {
            "session_date": day,
            "open": open_val,
            "high": high_val,
            "low": low_val,
            "close": close_val,
            "volume": _clean_float(volumes[idx]) if idx < len(volumes) else None,
            "adjusted_close": adj_val,
            "quality": None,
        }

    actions = []
    events = res.get("events") or {}
    for item in (events.get("dividends") or {}).values():
        amount = _clean_float(item.get("amount"))
        ts = item.get("date")
        if amount is None or ts is None:
            continue
        day = datetime.fromtimestamp(ts, tz=tz).date().isoformat()
        if start and day < start:
            continue
        actions.append({
            "action_type": "dividend",
            "effective_date": day,
            "amount": amount,
            "ratio": None,
            "currency": currency,
            "source": "yahoo",
        })
    for item in (events.get("splits") or {}).values():
        num = _clean_float(item.get("numerator"))
        den = _clean_float(item.get("denominator"))
        ts = item.get("date")
        if num is None or den is None or den <= 0 or num <= 0 or ts is None:
            continue
        day = datetime.fromtimestamp(ts, tz=tz).date().isoformat()
        if start and day < start:
            continue
        actions.append({
            "action_type": "split",
            "effective_date": day,
            "amount": None,
            "ratio": num / den,
            "currency": None,
            "source": "yahoo",
        })

    if not by_day and not start:
        raise ValueError('Yahoo returned no historical prices')

    definition = {
        "symbol": meta.get("symbol") or code,
        "name": meta.get("longName") or meta.get("shortName") or code,
        "instrument_type": instrument_type,
        "exchange": meta.get("exchangeName"),
        "timezone": tz_name,
        "currency": currency,
    }
    return {
        "prices": [by_day[day] for day in sorted(by_day)],
        "corporate_actions": sorted(actions, key=lambda x: (x["effective_date"], x["action_type"])),
        "definition": definition,
        "currency": currency,
        "instrument_type": instrument_type,
    }
