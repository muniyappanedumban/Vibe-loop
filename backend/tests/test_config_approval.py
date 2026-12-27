"""R67: while the switch is ON, a settings change waits for a second person, who approves exactly the differences."""
import pytest
from app import config_approval as CA, models as M
from app.db import SessionLocal
from tests.test_admin_roles import as_role
from tests.test_makerchecker import finance_staff

LAYER = "/admin/config/role:moderator"

@pytest.fixture
def on(client, admin):
    finance_staff(client)      # somebody else can approve
    with SessionLocal() as db: x = db.get(M.User, "u3"); was, x.role = x.role, "config_manager"; db.commit()
    assert client.put("/admin/approvals/settings", headers=admin, json={"appSettings": True}).status_code == 200
    yield
    with SessionLocal() as db:
        db.get(M.User, "u3").role = was
        if (r := db.get(M.KV, ("money", "makerchecker"))): db.delete(r)
        if (r := db.get(M.KV, ("config", "role:moderator"))): db.delete(r)
        db.commit()

def layer(client, h): return client.get("/admin/config/layers", headers=h).json()["layers"].get("role:moderator")
def ask(client, h, feats): r = client.put(LAYER, headers=h, json={"features": feats}); assert r.status_code == 202, r.text; return r.json()["request"]["id"]
def ok(client, h, rid): return client.post(f"/admin/approvals/requests/{rid}/approve", headers=h, json={})


def test_differences():
    a, b = {"x": {"k": 1, "gone": True}, "l": [1, 2]}, {"x": {"k": 2, "new": None}, "l": [1]}
    ch = CA.diff(a, b); assert CA.apply(a, ch) == b and len(ch) == 4
    assert CA.apply({**a, "other": 5}, ch) == {**b, "other": 5}                             # other people's changes stay
    with pytest.raises(Exception) as e: CA.apply({**a, "l": [9]}, ch)
    assert e.value.status_code == 409
    assert CA.apply(None, CA.diff(None, b)) == b and CA.apply(a, CA.diff(a, None)) is None and CA.diff(a, dict(a)) == []


def test_off_by_default(client, admin):
    assert client.get("/admin/config-approvals", headers=admin).json()["on"] is False
    assert client.put(LAYER, headers=admin, json={"features": {"blog": False}}).status_code == 200 and client.delete(LAYER, headers=admin).status_code == 200


def test_it_waits_for_another_person(client, admin, on):
    cfg = as_role(client, "config_manager"); rid = ask(client, admin, {"blog": False}); assert layer(client, admin) is None
    assert ok(client, admin, rid).status_code == 403                                        # not one's own
    x = next(i for i in client.get("/admin/config-approvals", headers=cfg).json()["items"] if i["id"] == rid)
    assert x["mayDecide"] and x["changes"] == [{"path": [], "new": {"features": {"blog": False}}}]
    assert ok(client, cfg, rid).json()["status"] == "executed" and layer(client, admin) == {"features": {"blog": False}}
    d = client.delete(LAYER, headers=admin); assert d.status_code == 202 and layer(client, admin)
    assert ok(client, cfg, d.json()["request"]["id"]).json()["status"] == "executed" and layer(client, admin) is None


def test_two_changes_and_a_changed_value(client, admin, on):
    cfg = as_role(client, "config_manager"); ok(client, cfg, ask(client, admin, {"blog": False}))
    a, b, c = ask(client, admin, {"blog": True}), ask(client, admin, {"blog": False, "live": False}), ask(client, admin, {})
    assert [ok(client, cfg, x).json()["status"] for x in (b, a, c)] == ["executed", "executed", "failed"]      # c would take away a value that is another one now
    assert layer(client, admin) == {"features": {"blog": True, "live": False}}


def test_a_draft_a_rollback_and_a_refusal(client, admin, on):
    cfg = as_role(client, "config_manager")
    client.put(LAYER + "/draft", headers=admin, json={"features": {"blog": False}})
    r = client.post(LAYER + "/publish", headers=admin, json={"reason": "for the test"}); assert r.status_code == 202
    assert client.get(LAYER + "/draft", headers=admin).json()["draft"]                       # stays until it is live
    assert ok(client, cfg, r.json()["request"]["id"]).json()["status"] == "executed" and client.get(LAYER + "/draft", headers=admin).json()["draft"] is None
    v = client.get(LAYER + "/history", headers=admin).json()[0]["version"]
    r = client.post(f"{LAYER}/rollback/{v}", headers=admin); assert r.status_code == 202 and layer(client, admin)
    assert client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/reject", headers=cfg, json={"note": "keep it"}).json()["status"] == "rejected" and layer(client, admin)


def test_money_and_the_switch_itself_need_finance(client, admin, on):
    cfg = as_role(client, "config_manager"); rid = ask(client, admin, {"store": True}); assert ok(client, cfg, rid).status_code == 403
    r = client.put("/admin/approvals/settings", headers=admin, json={"appSettings": False}); assert r.status_code == 202
    assert ok(client, cfg, r.json()["request"]["id"]).status_code == 403 and ok(client, finance_staff(client), r.json()["request"]["id"]).json()["status"] == "executed"
    assert client.put(LAYER, headers=admin, json={"features": {"blog": False}}).status_code == 200


def test_schedules_wait_and_permissions_are_asked_again(client, admin, on):
    cfg = as_role(client, "config_manager"); url = "/admin/feature-schedules"; one = {"key": "party", "feature": "blog", "on": True, "startAt": M.now_ms()}
    was = client.get(url, headers=admin).json(); r = client.put(url, headers=admin, json=[*was, one]); assert r.status_code == 202 and client.get(url, headers=admin).json() == was
    assert ok(client, cfg, r.json()["request"]["id"]).json()["status"] == "executed" and client.get(url, headers=admin).json() == [*was, one]
    r = client.put(url, headers=admin, json=was); ok(client, cfg, r.json()["request"]["id"]); assert client.get(url, headers=admin).json() == was
    from tests.conftest import login
    with SessionLocal() as db: x = db.get(M.User, "u3"); x.role = "ops_admin"; mail = x.email; db.commit()
    rid = ask(client, login(client, mail), {"blog": False})
    with SessionLocal() as db: db.get(M.User, "u3").role = "moderator"; db.commit()
    assert ok(client, cfg, rid).json()["status"] == "failed" and layer(client, admin) is None      # who asked may not change settings any more

def test_never_without_anybody_else(client, admin):
    with SessionLocal() as db:
        me = client.get("/me", headers=admin).json()["id"]; was = {u.id: u.role for u in db.query(M.User).filter(M.User.id != me)}
        for u in db.query(M.User).filter(M.User.id.in_(was)): u.role = "user"
        db.commit()
    try: assert client.put("/admin/approvals/settings", headers=admin, json={"appSettings": True}).status_code == 409
    finally:
        with SessionLocal() as db:
            for u in db.query(M.User).filter(M.User.id.in_(was)): u.role = was[u.id]
            db.commit()


def test_zones_and_sizes_wait_too(client, admin, on):
    cfg = as_role(client, "config_manager"); z = client.get("/admin/zones", headers=admin).json(); new = {**z, "try1": {"name": "Try one", "countries": ["IN"], "states": ["TN"]}}
    r = client.put("/admin/zones", headers=admin, json=new); assert r.status_code == 202 and "try1" not in client.get("/admin/zones", headers=admin).json()
    assert client.put("/admin/zones", headers=admin, json=z).status_code == 200                                      # no change: nothing to ask
    assert ok(client, cfg, r.json()["request"]["id"]).json()["status"] == "executed" and client.get("/admin/zones", headers=admin).json() == new
    r = client.put("/admin/zones", headers=admin, json=z); assert ok(client, cfg, r.json()["request"]["id"]).json()["status"] == "executed" and list(client.get("/admin/zones", headers=admin).json()) == list(z)
    s = client.get("/admin/slabs", headers=admin).json(); up = [{**x, "name": "Renamed"} if i == 0 else x for i, x in enumerate(s)]
    r = client.put("/admin/slabs", headers=admin, json=up); assert r.status_code == 202 and client.get("/admin/slabs", headers=admin).json() == s
    assert ok(client, cfg, r.json()["request"]["id"]).json()["status"] == "executed" and client.get("/admin/slabs", headers=admin).json() == up
    r = client.put("/admin/slabs", headers=admin, json=s); ok(client, cfg, r.json()["request"]["id"]); assert client.get("/admin/slabs", headers=admin).json() == s
