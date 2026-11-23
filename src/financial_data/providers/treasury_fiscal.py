"""U.S. Treasury Fiscal Data: Debt to the Penny."""

import json
from urllib.parse import urlencode

FIELDS = {"tot_pub_debt_out_amt", "debt_held_public_amt", "intragov_hold_amt"}


def fetch(code, start, request):
    if code not in FIELDS:
        raise ValueError("Unsupported Debt to the Penny field")
    base = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/debt_to_penny"
    rows, page, total = [], 1, None
    while True:
        params = {"fields": f"record_date,{code}", "sort": "record_date", "page[size]": 1000, "page[number]": page}
        if start:
            params["filter"] = "record_date:gte:" + start
        payload = json.loads(request(base + "?" + urlencode(params)))
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list) or not isinstance(payload.get("meta"), dict):
            raise ValueError("Treasury returned an error or invalid data")
        meta, batch = payload["meta"], payload["data"]
        if total is not None and total != int(meta["total-count"]):
            raise ValueError("Treasury data changed during pagination")
        total, pages = int(meta["total-count"]), int(meta["total-pages"])
        if meta["count"] != len(batch) or (not batch and total):
            raise ValueError("Incomplete Treasury page")
        for item in batch:
            value = item[code]
            rows.append({"observation_date": item["record_date"], "value": None if value is None or value == "null" else float(value), "status": None})
        if page >= pages:
            break
        page += 1
    if len(rows) != total:
        raise ValueError("Incomplete Treasury response")
    return {"frequency": "irregular", "unit": "USD", "observations": rows}
