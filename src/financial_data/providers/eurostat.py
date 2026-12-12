"""Eurostat JSON-stat: one explicitly selected time series."""

import json
import re
from urllib.parse import parse_qsl, urlencode


def _categories(dimension, size):
    index = dimension["category"]["index"]
    if isinstance(index, list):
        codes = index
    elif isinstance(index, dict):
        if sorted(index.values()) != list(range(size)):
            raise ValueError("Invalid Eurostat category indices")
        codes = [code for code, position in sorted(index.items(), key=lambda item: item[1])]
    else:
        raise ValueError("Invalid Eurostat category index")
    if len(codes) != size or len(set(codes)) != size:
        raise ValueError("Eurostat category count does not match dimension size")
    return codes


def _period(value, frequency):
    if frequency == "A" and re.fullmatch(r"\d{4}", value):
        return value + "-01-01"
    if frequency == "M" and re.fullmatch(r"\d{4}-\d{2}", value):
        return value + "-01"
    if frequency == "Q" and re.fullmatch(r"\d{4}-Q[1-4]", value):
        return f"{value[:4]}-{(int(value[-1]) - 1) * 3 + 1:02d}-01"
    raise ValueError("Unsupported Eurostat period or frequency")


def _cell(data, index):
    if isinstance(data, dict):
        return data.get(str(index))
    if isinstance(data, list):
        return data[index] if index < len(data) else None
    if data is None:
        return None
    raise ValueError("Invalid Eurostat value or status array")


def fetch(code, start, request):
    dataset, sep, query = code.partition("?")
    if not sep or not re.fullmatch(r"[A-Za-z0-9_]+", dataset):
        raise ValueError("Eurostat code requires a dataset and dimension filters")
    pairs = parse_qsl(query, keep_blank_values=True, strict_parsing=True)
    selection = dict(pairs)
    if len(selection) != len(pairs) or not selection or any(
        not re.fullmatch(r"[A-Za-z0-9_]+", k) or not re.fullmatch(r"[A-Za-z0-9_.-]+", v)
        or k.lower() in ("time", "lang", "sincetimeperiod", "untiltimeperiod", "lasttimeperiod")
        for k, v in pairs
    ):
        raise ValueError("Eurostat requires one explicit value per non-time dimension")
    url = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/" + dataset + "?" + urlencode({**selection, "lang": "en"})
    payload = json.loads(request(url))
    if not isinstance(payload, dict) or payload.get("class") != "dataset" or payload.get("version") != "2.0":
        raise ValueError("Eurostat returned an error or invalid JSON-stat")
    if "value" not in payload:
        raise ValueError("Eurostat response has no observation values")
    ids, sizes = payload["id"], payload["size"]
    if len(ids) != len(sizes) or len(set(ids)) != len(ids) or "time" not in ids:
        raise ValueError("Invalid Eurostat dimensions")
    if set(selection) != set(ids) - {"time"}:
        raise ValueError("Specify every Eurostat non-time dimension")
    dimensions = payload["dimension"]
    categories = {key: _categories(dimensions[key], size) for key, size in zip(ids, sizes)}
    if any(len(categories[key]) != 1 or categories[key][0] != value for key, value in selection.items()):
        raise ValueError("Eurostat returned multiple or unexpected dimension values")
    frequency = selection.get("freq")
    has_unit_dim = "unit" in ids
    if frequency not in ("A", "Q", "M") or (has_unit_dim and "unit" not in selection):
        raise ValueError("Eurostat frequency and unit must be explicitly selected")
    if has_unit_dim:
        unit = dimensions["unit"]["category"].get("label", {}).get(selection["unit"])
        if not unit:
            raise ValueError("Eurostat unit label is missing")
    else:
        indic_code = selection.get("indic")
        unit = (dimensions.get("indic", {}).get("category", {}).get("label", {}).get(indic_code)
                if indic_code else None) or "index / balance"
    reported_dataset = payload.get("extension", {}).get("id")
    if reported_dataset and reported_dataset.upper() != dataset.upper():
        raise ValueError("Eurostat returned a different dataset")
    count = len(categories["time"])
    for column in ("value", "status"):
        values = payload.get(column)
        if isinstance(values, list) and len(values) != count:
            raise ValueError(f"Incomplete Eurostat {column} array")
        if isinstance(values, dict) and any(not k.isdigit() or int(k) >= count for k in values):
            raise ValueError(f"Invalid Eurostat {column} index")
    definition = {"dataset": dataset.upper(), "dimensions": selection, "unit_label": unit}
    rows = []
    for index, period in enumerate(categories["time"]):
        day = _period(period, frequency)
        if start and day < start:
            continue
        rows.append({"observation_date": day, "value": _cell(payload.get("value"), index),
                     "status": _cell(payload.get("status"), index)})
    return {"frequency": frequency, "unit": unit, "definition": definition, "observations": rows}
