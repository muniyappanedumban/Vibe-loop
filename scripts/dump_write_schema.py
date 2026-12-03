"""Writes every POST/PUT/PATCH/DELETE route's body fields as JSON (method -> path -> fields, or null when the route takes any dict). Read by check_body_fields.mjs. Connects to nothing."""
import json, sys
sys.path.insert(0, __file__.rsplit("/scripts/", 1)[0] + "/backend")
from app.main import app  # noqa: E402

S = app.openapi(); C = S.get("components", {}).get("schemas", {})
def fields(s):
    """None = anything is taken (a dict body)."""
    if "$ref" in s: return fields(C[s["$ref"].rsplit("/", 1)[1]])
    for k in ("anyOf", "oneOf", "allOf"):
        if k in s:
            out = {}
            for x in s[k]:
                if x.get("type") == "null": continue
                f = fields(x)
                if f is None: return None
                out.update(f)
            return out
    if s.get("type") == "array": return {"[]": fields(s.get("items") or {})}
    if s.get("type") == "object" and "properties" not in s: return None
    if "properties" in s: return {k: None for k in s["properties"]} if s.get("additionalProperties") is not True else None
    return None
out = {}
for path, ops in S["paths"].items():
    for m, op in ops.items():
        if m.upper() not in ("POST", "PUT", "PATCH", "DELETE"): continue
        c = ((op.get("requestBody") or {}).get("content") or {}); s = (c.get("application/json") or {}).get("schema")
        out.setdefault(m.upper(), {})[path] = fields(s) if s else ({} if not c else None)
json.dump(out, sys.stdout)
