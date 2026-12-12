# -*- coding: utf-8 -*-
"""First look: save the API description, the report list, the job list and the default lists, then call every GET
endpoint once with plain example values."""
import json
import os
import re
import sys

from api import Api

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
api = Api(os.path.join(OUT, "calls.jsonl"))


def save(name, value):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        json.dump(value, f, indent=1)


status, raw = api.raw("GET", "/fineract-provider/fineract.json")
print("API description:", status, len(raw))
spec = json.loads(raw)
save("fineract.json", spec)

for name, path, query in [
    ("reports", "/reports", None), ("jobs", "/jobs", None), ("configurations", "/configurations", None),
    ("codes", "/codes", None), ("permissions", "/permissions", None), ("currencies", "/currencies", None),
    ("offices", "/offices", None), ("reports-template", "/reports/template", None),
]:
    status, value = api.get(path, query, tag="recon")
    print(name, status, len(value) if isinstance(value, list) else "")
    save(name + ".json", value)


def sample(p):
    name, schema = p["name"], p.get("schema", {})
    kind = schema.get("type")
    low = name.lower()
    if low == "dateformat":
        return "yyyy-MM-dd"
    if low == "locale":
        return "en"
    if "date" in low:
        return "2026-12-01"
    if kind == "boolean":
        return "true"
    if kind in ("integer", "number"):
        return {"offset": "0", "limit": "5"}.get(low, "1")
    return {"sortorder": "DESC", "orderby": "id"}.get(low, "a")


n = 0
for path, ops in sorted(spec["paths"].items()):
    op = ops.get("get")
    if not op:
        continue
    params = op.get("parameters", [])
    inner = re.sub(r"^/v1", "", path)
    for p in params:
        if p["in"] == "path":
            value = "1" if p.get("schema", {}).get("type") in ("integer", "number") else "1"
            inner = inner.replace("{" + p["name"] + "}", value)
    optional = {p["name"]: sample(p) for p in params if p["in"] == "query"}
    if any("date" in k.lower() for k in optional):
        optional.setdefault("dateFormat", "yyyy-MM-dd")
        optional.setdefault("locale", "en")
    tag = path
    if path.startswith("/v1/"):
        api.get(inner, None, tag=tag)
        if optional:
            api.get(inner, optional, tag=tag)
        n += 1
    else:
        print("other version, skipped for now:", path)
print("GET endpoints called:", n)
