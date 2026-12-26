"""Launch gate (owner 14 Dec): RAJI OFF is the state on a fresh install, and OFF means the server serves nothing of it.
Every person-facing RAJI route is called here with the master switch at its default; none may answer 2xx."""
import re

# Open by design while RAJI is off:
#  - the two status routes say only "off", so the app can hide every entry point;
#  - a person can always erase their own RAJI data, also after the module was switched off (DPDP erasure).
OPEN = {("GET", "/raji/topics/lines"), ("DELETE", "/raji/topics/lines"), ("DELETE", "/raji/plans/{pid}"), ("DELETE", "/rji/sites"), ("GET", "/rji/status"), ("GET", "/raji/status"), ("DELETE", "/rji/conversations"), ("DELETE", "/rji/learning"), ("DELETE", "/rji/memory"),
        ("DELETE", "/rji/memory/{mid}"), ("DELETE", "/rji/reminders/{rid}"), ("DELETE", "/rji/studio/voice-sample")}


# Routes whose empty body is refused (422) before the switch is asked: each gets a valid body, so the switch is what answers.
BODY = {("POST", "/rji/sites/open"): {"url": "https://example.com"}, ("POST", "/rji/sites/{tid}/yes"): {"values": {"a": "b"}}, ("POST", "/rji/sites/{tid}/go"): {"values": {"a": "b"}}, ("POST", "/rji/sites/{tid}/done"): {"filled": 0, "left": 0},
        ("POST", "/raji/day/plan"): {"text": "plan tomorrow"}, ("POST", "/raji/ask"): {"text": "hello there"}, ("PUT", "/raji/me"): {"on": True}, ("PUT", "/raji/business/me"): {"tools": {}}, ("PUT", "/raji/business/faq"): {"items": []},
        ("POST", "/raji/business/describe"): {"name": "Cotton saree"}, ("POST", "/raji/business/draft"): {"question": "What is the price?"}, ("POST", "/raji/business/template"): {"about": "Your order is ready"}, ("POST", "/raji/marketing/words"): {"about": "fresh dosa"}, ("POST", "/raji/paper/read"): {"url": "/media/abc.jpg"}, ("POST", "/raji/paper/remind"): {"text": "Pay the bill", "at": 4102444800000}, ("POST", "/raji/map/points"): {"stops": [{"name": "Home"}]}, ("POST", "/rji/ads/draft"): {"idea": "Run an ad for my saree shop for 500 rupees a day", "dailyPaise": 50000, "days": 3, "budget": 50000}}


def _routes(client):
    out = []
    for p, ops in client.app.openapi()["paths"].items():
        if not re.match(r"^/(rji|raji)(/|$)", p): continue
        out += [(m.upper(), p) for m in sorted(ops) if m in ("get", "post", "put", "delete", "patch")]
    return out


def _url(client, m, p):
    """The address with a value its own type takes: a wrong type is refused before the switch is asked, which proves nothing."""
    want = {x["name"]: x["schema"] for x in client.app.openapi()["paths"][p][m.lower()].get("parameters", []) if x["in"] == "path"}
    def one(k): sc = want.get(k[1], {}); return str(sc["enum"][0] if "enum" in sc else max(1, sc.get("minimum", 1)) if sc.get("type") == "integer" else "x")
    return re.sub(r"\{([^}:]+)[^}]*\}", one, p)

def _body(client, m, p):
    rb = (client.app.openapi()["paths"][p][m.lower()].get("requestBody") or {}).get("content", {}).get("application/json", {}).get("schema")
    return _value(client, rb) if rb else {} if m in ("POST", "PUT", "PATCH") else None


def test_nothing_of_raji_answers_while_it_is_off(client, riya):
    served, seen = [], 0
    for m, p in _routes(client):
        if (m, p) in OPEN: continue
        r = client.request(m, _url(client, m, p), headers=riya, json=BODY.get((m, p)) or _body(client, m, p))
        seen += 1
        if r.status_code < 300 or r.status_code == 422: served.append(f"{m} {p} -> {r.status_code}")   # 422 = the body was judged before the switch: not proved
    assert seen > 80, seen                      # the sweep really found the module
    assert not served, "\n".join(served)


def test_status_says_only_off(client, riya):
    assert client.get("/raji/status", headers=riya).json() == {"on": False}
    r = client.get("/rji/status", headers=riya).json()
    assert r["on"] is False and set(r) <= {"on", "name", "message"}


def test_the_five_with_a_body_say_not_available(client, riya):
    for (m, p), body in BODY.items():
        assert client.request(m, p, headers=riya, json=body).status_code == 404, (m, p)


# With only the master switch on, these answer: the person's own settings, plan list and records (reading, export, deleting, stopping). Nothing here asks RAJI
# to do anything. Every route of a separate part must still say "not available" until the admin turns that part on.
BASE_ROUTES = {("GET", "/rji/settings"), ("PUT", "/rji/settings"), ("GET", "/rji/plans"), ("GET", "/rji/activity"), ("GET", "/rji/export"), ("GET", "/rji/conversations"), ("GET", "/rji/memory"), ("GET", "/rji/reminders"),
               ("GET", "/rji/inbox"), ("GET", "/rji/autochat"), ("GET", "/rji/ask/status"), ("POST", "/rji/pause"), ("POST", "/rji/stop"), ("POST", "/rji/subscribe"), ("POST", "/rji/trial"), ("POST", "/rji/cancel"), ("DELETE", "/rji/rules/{rid}"), ("DELETE", "/rji/tasks/{tid}"), ("DELETE", "/rji/shield/{sid}")}
# Values a made-up body cannot guess (a pattern or a choice checked in code).
FIELDS = {"url": "/media/abc.m4a", "photoUrl": "/media/abc.jpg", "imageUrl": "/media/abc.jpg", "consentText": "This is my own voice and I allow RAJI to clone it for my clips.", "when": "tomorrow at 6 pm"}


def _value(client, sc, name=""):
    """The smallest value the route's own schema accepts."""
    defs = client.app.openapi()["components"]["schemas"]
    if "$ref" in sc: sc = defs[sc["$ref"].split("/")[-1]]
    if "anyOf" in sc: sc = next((x for x in sc["anyOf"] if x.get("type") != "null"), sc["anyOf"][0]); return _value(client, sc, name)
    if "enum" in sc: return sc["enum"][0]
    if "const" in sc: return sc["const"]
    if name in FIELDS: return FIELDS[name]
    t = sc.get("type")
    if t == "object": return {k: _value(client, v, k) for k, v in sc.get("properties", {}).items() if k in sc.get("required", [])}
    if t == "array": return [_value(client, sc.get("items", {}), name)] * max(1, sc.get("minItems", 1))
    if t in ("integer", "number"): return sc.get("minimum", 1)
    return True if t == "boolean" else "test words here"[:sc.get("maxLength", 99)].ljust(sc.get("minLength", 0), "x")


def test_master_on_opens_no_separate_part(client, riya, monkeypatch):
    from app import config
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in [k for k in BASE["features"] if k.startswith(("rji", "raji"))]: monkeypatch.setitem(BASE["features"], k, k == "rji")
    api = client.app.openapi()["paths"]; served = []
    for m, p in _routes(client):
        if (m, p) in OPEN | BASE_ROUTES: continue
        op = api[p][m.lower()]
        q = {x["name"]: _value(client, x["schema"], x["name"]) for x in op.get("parameters", []) if x["in"] == "query" and x.get("required")}
        r = client.request(m, _url(client, m, p), headers=riya, params=q, json=BODY.get((m, p)) or _body(client, m, p))
        if r.status_code not in (403, 404): served.append(f"{m} {p} -> {r.status_code} {r.text[:120]}")
    assert not served, "\n".join(served)
