"""People list filters and columns; RAJI's automatic first line on a support ticket (owner 14 Dec)."""
import pytest
from app import rji_support as RS
from app.cache import cache
from app.config_resolver import BASE

def test_people_filters(client, admin, riya):
    me = client.get("/me", headers=riya).json()["id"]; get = lambda q: client.get(f"/admin/users?limit=100&{q}", headers=admin)  # noqa: E731
    row = next(u for u in get("q=riya&more=true").json() if u["id"] == me); assert row["kind"] == "personal" and {"state", "phones", "plan", "closing"} <= set(row)
    assert "phones" not in get("q=riya").json()[0]      # the plain list is as before
    for q in ("status=active", "status=suspended", "status=closing", "status=quiet30", "status=never", "kind=personal", "kind=professional", "kind=organisation", "phone=android", "phone=none", "paid=true", "paid=false", "state=KL", "newest=true"):
        assert get(q).status_code == 200, q
    assert all(u["suspended"] for u in get("status=suspended").json()) and all(u["state"] == "KL" for u in get("state=KL&more=true").json())
    assert me in {u["id"] for u in get("q=riya&kind=personal").json()} and me not in {u["id"] for u in get("q=riya&kind=organisation").json()}
    assert get("status=nope").status_code == 400 and client.get("/admin/users?status=active", headers=riya).status_code == 403

@pytest.fixture
def raji(client, admin, monkeypatch):
    for k in ("rji", "rjiSupport"): monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr("app.help_center._articles", lambda db, c: [{"slug": "pw", "title": "Change your password", "summary": "Open Settings, then Security, to change your password.", "kind": "help", "items": []}])
    cache.clear(); yield
    client.put("/admin/rji/support", headers=admin, json={"autoReply": "off"}); cache.clear()

def new(client, who, subject, details="I want to change my password but cannot find the place.", category="technical"):
    r = client.post("/support/tickets", headers=who, json={"module": "glow", "category": category, "subject": subject, "details": details}); assert r.status_code == 200, r.text; return r.json()

def test_raji_first_line(client, admin, riya, raji):
    assert RS.DEFAULTS["autoReply"] == "off" and new(client, riya, "Change password please")["conversation"] == []
    assert client.put("/admin/rji/support", headers=admin, json={"autoReply": "always"}).json()["autoReply"] == "always"
    t = new(client, riya, "Where is change password"); c = t["conversation"]; assert len(c) == 1 and c[0]["from"] == "raji" and "Security" in c[0]["text"] and "a person from our team" in c[0]["text"]
    v = client.get(f"/admin/support/tickets/{t['id']}/view", headers=admin).json(); assert v["status"] == "open" and v["sla"]["ackAt"] is None      # it is no staff answer: the timer runs on
    assert new(client, riya, "Password and payment", category="payment")["conversation"] == []
    assert new(client, riya, "Account hacked", "My account was hacked, change password now")["conversation"] == []
    monkey = client.put("/admin/rji/support", headers=admin, json={"autoReply": "sometimes"}); assert monkey.status_code == 422

def test_only_while_closed(client, admin, riya, raji, monkeypatch):
    client.put("/admin/rji/support", headers=admin, json={"autoReply": "closed"})
    monkeypatch.setattr("app.help_center.availability", lambda db, d=None: {"status": "available"}); assert new(client, riya, "Password page missing")["conversation"] == []
    monkeypatch.setattr("app.help_center.availability", lambda db, d=None: {"status": "closed"}); assert len(new(client, riya, "Find the password screen")["conversation"]) == 1
