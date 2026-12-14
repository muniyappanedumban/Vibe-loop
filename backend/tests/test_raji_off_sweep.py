"""Launch gate (owner 14 Dec): RAJI OFF is the state on a fresh install, and OFF means the server serves nothing of it.
Every person-facing RAJI route is called here with the master switch at its default; none may answer 2xx."""
import re

# Open by design while RAJI is off:
#  - the two status routes say only "off", so the app can hide every entry point;
#  - a person can always erase their own RAJI data, also after the module was switched off (DPDP erasure).
OPEN = {("GET", "/rji/status"), ("GET", "/raji/status"), ("DELETE", "/rji/conversations"), ("DELETE", "/rji/learning"), ("DELETE", "/rji/memory"),
        ("DELETE", "/rji/memory/{mid}"), ("DELETE", "/rji/reminders/{rid}"), ("DELETE", "/rji/studio/voice-sample")}


# Routes whose empty body is refused (422) before the switch is asked: each gets a valid body, so the switch is what answers.
BODY = {("POST", "/raji/day/plan"): {"text": "plan tomorrow"}, ("POST", "/raji/ask"): {"text": "hello there"}, ("PUT", "/raji/me"): {"on": True}, ("PUT", "/raji/business/me"): {"tools": {}}, ("PUT", "/raji/business/faq"): {"items": []},
        ("POST", "/raji/business/describe"): {"name": "Cotton saree"}, ("POST", "/raji/business/draft"): {"question": "What is the price?"}}


def _routes(client):
    out = []
    for p, ops in client.app.openapi()["paths"].items():
        if not re.match(r"^/(rji|raji)(/|$)", p): continue
        out += [(m.upper(), p) for m in sorted(ops) if m in ("get", "post", "put", "delete", "patch")]
    return out


def test_nothing_of_raji_answers_while_it_is_off(client, riya):
    served, seen = [], 0
    for m, p in _routes(client):
        if (m, p) in OPEN: continue
        url = re.sub(r"\{[^}]+\}", "x", p)
        r = client.request(m, url, headers=riya, json=BODY.get((m, p), {}) if m in ("POST", "PUT", "PATCH") else None)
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
