"""Audit A/S15 (API contract), vibeloop6: an app that is already installed keeps working after a server change.
docs/api/openapi.json is the saved contract (scripts/gen_docs.py writes it). The server may add routes and optional fields freely. It may
not remove or rename a saved route, or start to require something a saved request doesn't send. If a change is meant: regenerate the
file in the same commit, after every app version that uses the old form is gone, and say so in CHANGED_EXPECTATIONS.
Not seen yet, and these can break an installed app too: a narrower list of allowed values, a changed type, a lower maximum length, and a
newly required field inside a nested object."""
import json
import pathlib
from app.main import app

SAVED = json.loads((pathlib.Path(__file__).parents[2] / "docs/api/openapi.json").read_text())
METHODS = ("get", "post", "put", "patch", "delete")


def operations(spec): return {(m, p): o for p, d in spec["paths"].items() for m, o in d.items() if m in METHODS}


def schema(spec, s):
    while isinstance(s, dict) and "$ref" in s: s = spec["components"]["schemas"][s["$ref"].split("/")[-1]]
    return s or {}


def required(spec, op):
    """What a request must send: required query/header values, a required body, and the body's required top-level fields."""
    out = {f"{p['in']} {p['name']}" for p in op.get("parameters", []) if p.get("required") and p["in"] != "path"}
    body = op.get("requestBody") or {}
    if body.get("required"): out.add("a body")
    return out | {f"body {n}" for c in body.get("content", {}).values() for n in schema(spec, c.get("schema")).get("required", [])}


def breaks(old, new):
    a, b = operations(old), operations(new)
    return [f"{m.upper()} {p}: removed" for m, p in a if (m, p) not in b] + \
           [f"{m.upper()} {p}: now needs {', '.join(sorted(x))}" for (m, p), o in a.items() if (m, p) in b and (x := required(new, b[m, p]) - required(old, o))]


def test_the_server_still_answers_every_saved_request(client):
    assert len(operations(SAVED)) > 1000
    assert breaks(SAVED, app.openapi()) == []


def test_the_check_sees_a_removed_route_and_a_new_required_field(client):
    new = json.loads(json.dumps(SAVED)); new["paths"].pop("/posts/{pid}")
    op = new["paths"]["/posts"]["post"]; schema(new, next(iter(op["requestBody"]["content"].values()))["schema"]).setdefault("required", []).append("colour")
    found = breaks(SAVED, new)
    assert any(x.endswith("/posts/{pid}: removed") for x in found) and any("now needs body colour" in x for x in found)
