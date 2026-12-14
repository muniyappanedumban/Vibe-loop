"""Audit A/S15 (API contract), vibeloop6: an app that is already installed keeps working after a server change.
docs/api/openapi.json is the saved contract (scripts/gen_docs.py writes it). The server may add routes and optional fields freely. It may
not remove or rename a saved route, or refuse a request the saved contract allows: a newly required value, another type, fewer allowed
values, a tighter limit or another pattern, at any depth. If a change is meant: regenerate the file in the same commit, after every app
version that uses the old form is gone, and say so in CHANGED_EXPECTATIONS.
Not seen: answers (most have no schema), and rules the code checks itself after the request is read."""
import json
import pathlib
import re
import pytest
from app.main import app

SAVED = json.loads((pathlib.Path(__file__).parents[2] / "docs/api/openapi.json").read_text())
METHODS = ("get", "post", "put", "patch", "delete")
INF = float("inf")
TYPES = {bool: "boolean", int: "integer", float: "number", str: "string", type(None): "null", list: "array", dict: "object"}

# Meant changes: what the server now refuses, and why no installed app sends it.
MEANT = {f"POST /addons/{p}: body.currency: now only ['INR']" for p in ("convs/{cid}/tabs", "b6/convs/{cid}/gifts", "b9/convs/{cid}/budgets")} | \
        {f"{o}: body.target.states[]: tighter limit ({k})" for o in ("POST /admin/promos", "PATCH /admin/promos/{pid}") for k in ("length", "shortest length")} | \
        {"GET /feed: query cursor: type was integer, now string"}
# currency: India only (R44), the app sends none and INR is the default. states: state codes; only the admin page sends them, as codes. feed cursor: a query string either way; digits still read as before, a keyset string only with feedPrecompute.


def operations(spec): return {(m, p): o for p, d in spec["paths"].items() for m, o in d.items() if m in METHODS}


def schema(spec, s):
    while isinstance(s, dict) and "$ref" in s: s = spec["components"]["schemas"][s["$ref"].split("/")[-1]]
    return s if isinstance(s, dict) else {}


def choices(spec, s):
    s = schema(spec, s); many = s.get("anyOf") or s.get("oneOf")
    return [c for x in many for c in choices(spec, x)] if many else [s]


def values(s):
    """The only values it allows, also when they are written as a pattern such as ^(ban|post)$."""
    if "const" in s: return [s["const"]]
    m = re.fullmatch(r"\^(?:\(([\w|-]+)\)|([\w-]+))\$", s.get("pattern") or "")
    return s.get("enum") or (m and (m[1] or m[2]).split("|")) or None


def types(s):
    """The JSON types it takes; None is any."""
    t = s.get("type")
    if t: return {t} if isinstance(t, str) else set(t)
    return {TYPES[type(v)] for v in values(s)} if values(s) else None


def limits(s):
    """Every limit as a number that may only grow."""
    return {"length": s.get("maxLength", INF), "shortest length": -s.get("minLength", 0), "items": s.get("maxItems", INF), "fewest items": -s.get("minItems", 0),
            "highest": min((s.get("maximum", INF), 1), (s.get("exclusiveMaximum", INF), 0)), "lowest": min((-s.get("minimum", -INF), 1), (-s.get("exclusiveMinimum", -INF), 0))}


def tighter(old, a, new, b, at, seen=()):
    """What value `a` of the old spec allows and value `b` of the new one refuses."""
    if isinstance(a, dict) and "$ref" in a:
        if (key := (a["$ref"], json.dumps(b, sort_keys=True))) in seen: return []
        seen = (*seen, key)
    out, now = [], choices(new, b)
    for x in choices(old, a):      # each old form must still fit one of the new ones; the closest one names the problem
        out += min((one(old, x, new, y, at, seen) for y in now), key=len)
    return out


def one(old, a, new, b, at, seen):
    ta, tb = types(a), types(b)
    if tb is not None and (ta is None or any(t not in tb and not (t == "integer" and "number" in tb) for t in ta)):
        return [f"{at}: type was {'any' if ta is None else '/'.join(sorted(ta))}, now {'/'.join(sorted(tb))}"] * 99   # the furthest form of all
    out, va, vb = [], values(a), values(b)
    if vb is not None and va is None: out.append(f"{at}: now only {vb}")
    elif vb is not None and (gone := [v for v in va if v not in vb]): out.append(f"{at}: no longer allows {gone}")
    if va is None and vb is None:
        la, lb = limits(a), limits(b); out += [f"{at}: tighter limit ({k})" for k in la if lb[k] < la[k]]
        if b.get("pattern") and b["pattern"] != a.get("pattern"): out.append(f"{at}: another pattern")
    pa, pb = a.get("properties", {}), b.get("properties", {})
    out += [f"{at}: now needs {n}" for n in b.get("required", []) if n not in a.get("required", [])]
    for n in pa:
        if n in pb: out += tighter(old, pa[n], new, pb[n], f"{at}.{n}", seen)
        elif b.get("additionalProperties") is False: out.append(f"{at}: refuses {n}")
    if isinstance(b.get("additionalProperties"), dict): out += tighter(old, a.get("additionalProperties", {}), new, b["additionalProperties"], f"{at}.*", seen)
    if "items" in b: out += tighter(old, a.get("items", {}), new, b["items"], f"{at}[]", seen)
    return out


def request(spec, op):
    """(values by place and name, body by content type)"""
    return {(p["in"], p["name"]): p for p in op.get("parameters", [])}, (op.get("requestBody") or {}).get("content", {})


def changes(old, o, new, n):
    (pa, ba), (pb, bb) = request(old, o), request(new, n); out = []
    for (where, name), p in pb.items():
        q = pa.get((where, name))
        if where != "path" and p.get("required") and not (q and q.get("required")): out.append(f"now needs {where} {name}")
        if q: out += tighter(old, q.get("schema", {}), new, p.get("schema", {}), f"{where} {name}")
    if (n.get("requestBody") or {}).get("required") and not (o.get("requestBody") or {}).get("required"): out.append("now needs a body")
    for kind in ba:
        if kind in bb: out += tighter(old, ba[kind].get("schema", {}), new, bb[kind].get("schema", {}), "body")
        elif bb: out.append(f"no longer takes {kind}")
    return list(dict.fromkeys(out))


def breaks(old, new):
    a, b = operations(old), operations(new)
    return [f"{m.upper()} {p}: removed" for m, p in a if (m, p) not in b] + \
           [f"{m.upper()} {p}: {x}" for (m, p), o in a.items() if (m, p) in b for x in changes(old, o, new, b[m, p])]


def test_the_server_still_answers_every_saved_request(client):
    assert len(operations(SAVED)) > 1000
    assert set(breaks(SAVED, app.openapi())) == MEANT


def spec(body, **parts):
    return {"paths": {"/x": {"post": {"requestBody": {"content": {"application/json": {"schema": body}}}}}}, "components": {"schemas": parts}}


S, I, REF = {"type": "string"}, {"type": "integer"}, {"$ref": "#/components/schemas/N"}
NULL = {"type": "null"}


@pytest.mark.parametrize("old,new,found", [
    (S, I, "type was string, now integer"),
    ({}, S, "type was any, now string"),
    ({"anyOf": [S, NULL]}, S, "type was null, now string"),
    ({**S, "enum": ["a", "b"]}, {**S, "enum": ["a"]}, "no longer allows ['b']"),
    ({**S, "pattern": "^(a|b)$"}, {**S, "pattern": "^(a|c)$"}, "no longer allows ['b']"),
    (S, {**S, "enum": ["a"]}, "now only ['a']"),
    ({**S, "maxLength": 9}, {**S, "maxLength": 8}, "tighter limit (length)"),
    (S, {**S, "minLength": 1}, "tighter limit (shortest length)"),
    (I, {**I, "minimum": 0}, "tighter limit (lowest)"),
    ({**I, "minimum": 0}, {**I, "exclusiveMinimum": 0}, "tighter limit (lowest)"),
    ({**I, "maximum": 9}, {**I, "exclusiveMaximum": 9}, "tighter limit (highest)"),
    (S, {**S, "pattern": "^x+$"}, "another pattern"),
    ({"type": "array", "items": S}, {"type": "array", "items": I}, "[]: type was string, now integer"),
    ({"type": "object", "additionalProperties": S}, {"type": "object", "additionalProperties": I}, ".*: type was string, now integer"),
    ({"type": "object", "properties": {"a": S}}, {"type": "object", "additionalProperties": False}, "refuses a"),
    ({"type": "object", "properties": {"a": {"type": "object"}}}, {"type": "object", "properties": {"a": {"type": "object", "required": ["b"]}}}, ".a: now needs b"),
])
def test_the_check_sees_a_request_that_is_now_refused(old, new, found):
    assert [x for x in breaks(spec(old), spec(new)) if found in x]


@pytest.mark.parametrize("old,new", [
    (I, {"type": "number"}), (S, {"anyOf": [S, NULL]}), (S, {}), ({**S, "enum": ["a"]}, {**S, "enum": ["a", "b"]}), ({**S, "enum": ["a"]}, S),
    ({**S, "pattern": "^(a|b)$"}, {**S, "pattern": "^(a|b|c)$"}), ({**S, "maxLength": 8}, {**S, "maxLength": 9}), ({**I, "exclusiveMinimum": 0}, {**I, "minimum": 0}),
    ({"type": "object"}, {"type": "object", "properties": {"a": S}}),
])
def test_a_looser_request_is_fine(old, new): assert breaks(spec(old), spec(new)) == []


def test_a_schema_that_holds_itself_is_read_to_its_end():
    tree = {"type": "object", "properties": {"kids": {"type": "array", "items": REF}, "name": S}}
    tight = {**tree, "properties": {**tree["properties"], "name": {**S, "maxLength": 5}}}
    assert breaks(spec(REF, N=tree), spec(REF, N=tree)) == [] and breaks(spec(REF, N=tree), spec(REF, N=tight))


def test_the_check_sees_a_removed_route_and_a_new_required_value():
    new = json.loads(json.dumps(SAVED)); new["paths"].pop("/posts/{pid}")
    new["paths"]["/posts"]["post"].setdefault("parameters", []).append({"in": "query", "name": "colour", "required": True, "schema": S})
    found = breaks(SAVED, new)
    assert any(x.endswith("/posts/{pid}: removed") for x in found) and "POST /posts: now needs query colour" in found
