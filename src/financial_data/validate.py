"""Validate a provider batch before any observation is written."""

from datetime import date
import math


def observations(rows):
    seen = set()
    missing = 0
    for row in rows:
        day = date.fromisoformat(row["observation_date"])
        if day in seen:
            raise ValueError(f"Duplicate observation date: {day}")
        seen.add(day)
        value = row["value"]
        if value is None:
            missing += 1
        elif not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"Invalid observation value on {day}")
    return {"missing_values": missing, "continuity": "not checked: no reliable calendar"}


def prices(rows):
    seen = set()
    for row in rows:
        day = date.fromisoformat(row["session_date"])
        if day in seen:
            raise ValueError(f"Duplicate session date: {day}")
        seen.add(day)
        for field in ("open", "high", "low", "close", "volume"):
            value = row[field]
            if value is not None and (not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0):
                raise ValueError(f"Invalid {field} on {day}")
        if row["close"] is None:
            raise ValueError(f"Missing close on {day}")
        low, high = row["low"], row["high"]
        if (low is not None and high is not None and low > high) or any(
            value is not None and ((low is not None and value < low) or (high is not None and value > high))
            for value in (row["open"], row["close"])
        ):
            raise ValueError(f"Inconsistent OHLC on {day}")
    return {"continuity": "not checked: no reliable calendar"}
