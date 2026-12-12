"""Validate a provider batch before any observation or price is written."""

from datetime import date
import math


def observations(rows, *, relative_moves=True):
    seen = set()
    missing = 0
    ordered = []
    for row in rows:
        day = date.fromisoformat(row["observation_date"])
        if day in seen:
            raise ValueError(f"Duplicate observation date: {day}")
        seen.add(day)
        value = row["value"]
        if value is None:
            missing += 1
        elif isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"Invalid observation value on {day}")
        else:
            ordered.append((day, float(value)))
    ordered.sort(key=lambda item: item[0])
    extreme = []
    if relative_moves:
        for (_, prev_val), (day, cur_val) in zip(ordered, ordered[1:]):
            if prev_val > 0 and cur_val > 0 and abs(cur_val / prev_val - 1.0) > 0.5:
                extreme.append(day.isoformat())
    quality = {"missing_values": missing, "continuity": "not checked: no reliable calendar"}
    if not relative_moves:
        quality["extreme_moves"] = "not checked: values are returns, not levels"
    if extreme:
        quality["extreme_moves"] = {"count": len(extreme), "sample_dates": extreme[:5]}
    return quality


def prices(rows, corporate_actions=None, *, strict_ohlc=True):
    seen = set()
    missing_fields = 0
    ohlc_bad = []
    ordered = []
    adjusted_ordered = []
    split_dates = {
        action["effective_date"]
        for action in (corporate_actions or ())
        if action.get("action_type") == "split"
    }
    for row in rows:
        day = date.fromisoformat(row["session_date"])
        if day in seen:
            raise ValueError(f"Duplicate session date: {day}")
        seen.add(day)
        for field in ("open", "high", "low", "close", "volume"):
            value = row[field]
            if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0):
                raise ValueError(f"Invalid {field} on {day}")
            if value is None and field != "close":
                missing_fields += 1
        if row["close"] is None:
            raise ValueError(f"Missing close on {day}")
        low, high = row["low"], row["high"]
        if (low is not None and high is not None and low > high) or any(
            value is not None and ((low is not None and value < low) or (high is not None and value > high))
            for value in (row["open"], row["close"])
        ):
            if strict_ohlc:
                raise ValueError(f"Inconsistent OHLC on {day}")
            ohlc_bad.append(day.isoformat())
        ordered.append((day, float(row["close"])))
        adjusted = row.get("adjusted_close")
        if adjusted is not None:
            if isinstance(adjusted, bool) or not isinstance(adjusted, (int, float)) or not math.isfinite(adjusted) or adjusted <= 0:
                raise ValueError(f"Invalid adjusted_close on {day}")
            adjusted_ordered.append((day, float(adjusted)))

    ordered.sort(key=lambda item: item[0])
    gaps = []
    extreme = []
    for (prev_day, prev_close), (cur_day, cur_close) in zip(ordered, ordered[1:]):
        if (cur_day - prev_day).days > 10:
            gaps.append(f"{prev_day.isoformat()}..{cur_day.isoformat()}")
        if prev_close > 0 and cur_day.isoformat() not in split_dates and abs(cur_close / prev_close - 1.0) > 0.5:
            extreme.append(cur_day.isoformat())

    adjusted_ordered.sort(key=lambda item: item[0])
    adjusted_extreme = [day.isoformat() for (_, previous), (day, current) in zip(adjusted_ordered, adjusted_ordered[1:])
                        if abs(current / previous - 1.0) > 0.5]
    quality = {"continuity": "not checked: no reliable calendar"}
    if adjusted_extreme:
        quality["adjusted_extreme_moves"] = {"count": len(adjusted_extreme), "sample_dates": adjusted_extreme[:5]}
    if missing_fields:
        quality["missing_ohlcv_fields"] = missing_fields
    if ohlc_bad:
        quality["ohlc_inconsistencies"] = {"count": len(ohlc_bad), "sample_dates": ohlc_bad[:5]}
    if gaps:
        quality["large_gaps"] = {"count": len(gaps), "sample_ranges": gaps[:5]}
    if extreme:
        quality["extreme_moves"] = {"count": len(extreme), "sample_dates": extreme[:5]}
    return quality
