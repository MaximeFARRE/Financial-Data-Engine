"""INSEE Melodi: a single fully specified series and measure."""

import json
import re
from urllib.parse import parse_qsl, urlencode

from .ecb import _date


def dimensions(dataset, request):
    if not isinstance(dataset, str) or not re.fullmatch(r"[A-Z0-9_]+", dataset):
        raise ValueError("Invalid INSEE dataset identifier")
    payload = json.loads(request("https://api.insee.fr/melodi/range/" + dataset))
    if payload.get("code") != dataset or not isinstance(payload.get("range"), list):
        raise ValueError("Invalid INSEE dimension catalog")
    return payload


def fetch(code, start, request):
    path, sep, query = code.partition("?")
    dataset, slash, measure = path.partition("/")
    if not sep or not slash or not re.fullmatch(r"[A-Z0-9_]+", dataset) or not re.fullmatch(r"[A-Z0-9_]+", measure):
        raise ValueError("INSEE code must specify dataset, measure and dimensions")
    pairs = parse_qsl(query, keep_blank_values=True, strict_parsing=True)
    dims = dict(pairs)
    if len(dims) != len(pairs) or not {"FREQ", "UNIT_MEASURE"}.issubset(dims) or any(
        not re.fullmatch(r"[A-Z0-9_]+", k) or not re.fullmatch(r"[A-Za-z0-9_.-]+", v)
        or k in ("TIME_PERIOD", "page") for k, v in pairs
    ):
        raise ValueError("INSEE requires explicit single values for every non-time dimension")
    page, rows = 1, []
    while True:
        params = urlencode({**dims, "page": page})
        payload = json.loads(request("https://api.insee.fr/melodi/data/" + dataset + "?" + params))
        batch, paging = payload.get("observations"), payload.get("paging")
        if payload.get("identifier") != dataset or not isinstance(batch, list) or not isinstance(paging, dict):
            raise ValueError("Invalid INSEE response")
        if not batch:
            raise ValueError("INSEE returned an empty or incomplete series")
        for item in batch:
            actual = item["dimensions"]
            if {k: v for k, v in actual.items() if k != "TIME_PERIOD"} != dims:
                raise ValueError("INSEE returned different or multiple series dimensions")
            measures = item["measures"]
            if measure not in measures:
                raise ValueError("INSEE measure not present in observation")
            value = measures[measure].get("value")
            attrs = item.get("attributes", {})
            if value is not None:
                value = float(value) * 10 ** int(attrs.get("UNIT_MULT", actual.get("UNIT_MULT", "0")))
            day = _date(actual["TIME_PERIOD"])
            if not start or day >= start:
                rows.append({"observation_date": day, "value": value,
                             "status": json.dumps(attrs, sort_keys=True) if attrs else None})
        if paging.get("isLast") is True:
            break
        if not paging.get("next"):
            raise ValueError("Incomplete INSEE pagination")
        page += 1
    return {"frequency": dims["FREQ"], "unit": dims["UNIT_MEASURE"],
            "definition": {"dimensions": dims, "measure": measure}, "observations": rows}
