"""REST_23 W 51-55: one section for every brand, a manager sees only their own, suspending as a right of its own, quiet for a time, and one's own account."""
import pytest
from app import models as M, perms as P
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from app.promotions import Promotion
from tests.test_staff_security import staff

ON = ("brandDesk", "quietAccount", "suspendDays", "access_v2", "accountCard", "adminFindById")
@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ON: monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()

@pytest.fixture
def two(client, admin):
    ids = []
    for n in ("Red House", "Blue House"):
        r = client.post("/admin/brands", headers=admin, json={"name": n, "ownership": "own"}); assert r.status_code == 200, r.text; ids.append(r.json()["id"])
    with SessionLocal() as db:
        for b in ids: db.add(Promotion(id=f"pr_{b}"[:40], brand_id=b, title="Hello", status="live", format="image", created_by="x", created_handle="x", edited_by="x", edited_handle="x"))
        db.commit()
    return ids

def manager(client, brands, role="marketing_admin"):
    h, uid = staff(client, "u5@demo.vibeloop.app", role)
    with SessionLocal() as db: kv_put(db, "staff_scope", uid, {"brands": brands}); db.commit()
    return h, uid


def test_off_then_the_parts_of_a_brand(client, admin, two, monkeypatch):
    red, _ = two
    monkeypatch.setitem(BASE["features"], "brandDesk", False); assert client.get("/admin/brand-desk", headers=admin).status_code == 404
    monkeypatch.setitem(BASE["features"], "brandDesk", True)
    u = f"/admin/brand-desk/{red}"; why = {"reason": "Set up for the launch"}
    assert client.put(u, headers=admin, json={"parts": ["nothing"], **why}).status_code == 422 and client.put("/admin/brand-desk/brd_x", headers=admin, json={"parts": [], **why}).status_code == 404
    assert client.put(u, headers=admin, json={"parts": ["money", "promotions"], "reason": " "}).status_code == 422
    r = client.put(u, headers=admin, json={"parts": ["promotions", "money"], **why}); assert r.status_code == 200, r.text
    d = client.get("/admin/brand-desk", headers=admin).json(); one = next(x for x in d["items"] if x["id"] == red)
    assert [p["key"] for p in one["parts"]] == ["money", "promotions"] and one["parts"][1]["number"] == {"name": "Running now", "value": 1} and d["canChange"]
    h, _ = staff(client, "u5@demo.vibeloop.app", "marketing_admin")      # no right for money: the part isn't there
    d = client.get("/admin/brand-desk", headers=h).json(); assert [p["key"] for x in d["items"] if x["id"] == red for p in x["parts"]] == ["promotions"] and not d["canChange"]

def test_a_manager_sees_only_their_brand(client, admin, two):
    red, blue = two; h, _ = manager(client, [red])
    g = lambda u, **k: client.get(u, headers=h, **k)
    assert [x["id"] for x in g("/admin/brand-desk").json()["items"]] == [red] and [x["id"] for x in g("/admin/brands").json()] == [red]
    ps = g("/admin/promotions"); assert ps.status_code == 200, ps.text
    ps = ps.json(); ps = ps if isinstance(ps, list) else ps["items"]; assert ps and {x["brandId"] for x in ps} == {red}
    assert g("/admin/promotions", params={"brandId": blue}).status_code == 403
    assert g(f"/admin/promotions/pr_{red}/versions").status_code == 200 and g(f"/admin/promotions/pr_{blue}/versions").status_code == 403 and g("/admin/promotions/pr_none/versions").status_code == 403
    for u in ("/admin/users", "/admin/overview", "/admin/search?q=riya", "/admin/exact?q=usr_riya", "/admin/promotions/summary", "/admin/payouts"): assert g(u).status_code == 403, u      # a page nobody answered for is closed

def test_a_manager_changes_nothing_of_another_brand(client, admin, two):
    red, blue = two; h, uid = manager(client, [red])
    assert client.post(f"/admin/promotions/pr_{blue}/pause", headers=h, json={"reason": "Not mine"}).status_code == 403
    assert client.post("/admin/promotions", headers=h, json={"brandId": blue, "title": "x"}).status_code == 403
    assert client.put(f"/admin/brands/{red}/admins", headers=h, json={"userIds": [uid]}).status_code == 403 and client.post(f"/admin/brands/{red}/archive", headers=h).status_code == 403
    assert client.put(f"/admin/promotions/pr_{red}", headers=h, json={"brandId": blue, "title": "x"}).status_code == 403      # never moved to another brand
    assert client.post(f"/admin/promotions/pr_{red}/pause", headers=h, json={"reason": "Wrong picture"}).status_code == 200

def test_the_limit_is_saved_and_an_old_page_does_not_take_it_away(client, admin, two):
    red, _ = two; _, uid = staff(client, "u5@demo.vibeloop.app", "marketing_admin"); u = f"/admin/staff/{uid}/scope"
    assert client.put(u, headers=admin, json={"brands": ["brd_none"], "reason": "Her brand"}).status_code == 400
    assert client.put(u, headers=admin, json={"brands": [red], "reason": "Her brand"}).status_code == 200
    assert client.put(u, headers=admin, json={"modules": ["glow"], "reason": "Glow only"}).status_code == 200 and client.get(u, headers=admin).json()["brands"] == [red]
    assert client.put(u, headers=admin, json={"brands": [], "reason": "All brands again"}).status_code == 200 and client.get(u, headers=admin).json()["brands"] == []

def test_suspending_is_a_right_of_its_own(client, admin):
    assert "users.suspend" in P.expand_actions({"users.write"}) and "users.suspend" in P.expand_actions({"users.write", "users.delete"})      # as before
    assert not {"users.suspend", "users.no_suspend"} & P.expand_actions({"users.write", "users.no_suspend"}) and "users.suspend" not in P.expand_actions({"users.read"})
    h, uid = staff(client, "u5@demo.vibeloop.app", "custom")
    with SessionLocal() as db: kv_put(db, P.CUSTOM_NS, "def:desk", {"perms": ["users.read", "users.write", "users.no_suspend"]}); kv_put(db, P.CUSTOM_NS, f"user:{uid}", {"name": "desk"}); db.commit()
    for m, u, b in (("PATCH", "/admin/users/u1", {"suspended": True}), ("POST", "/admin/users/suspend", {"ids": ["u1"], "suspended": True, "reason": "Spam again"})):
        r = client.request(m, u, headers=h, json=b); assert r.status_code == 403 or "users.suspend" in r.text, r.text
    with SessionLocal() as db: assert not db.get(M.User, "u1").suspended

def test_quiet_for_a_time(client, admin, monkeypatch):
    u = "/admin/safety/accounts/u1/action"; b = {"action": "quiet", "reason": "The same comment many times"}
    until = lambda: (_u() or {}).get("restrictedUntil")
    def _u():
        with SessionLocal() as db: return dict(db.get(M.User, "u1").settings or {})
    assert client.post(u, headers=admin, json=b).status_code == 400      # how long is always said
    monkeypatch.setitem(BASE["features"], "quietAccount", False); assert client.post(u, headers=admin, json={**b, "days": 3}).status_code == 403
    monkeypatch.setitem(BASE["features"], "quietAccount", True); now = M.now_ms(); r = client.post(u, headers=admin, json={**b, "days": 3}); assert r.status_code == 200, r.text
    assert abs(until() - now - 3 * 86_400_000) < 60_000 and r.json()["until"] == until()
    with SessionLocal() as db: assert not db.get(M.User, "u1").suspended and db.query(M.Notice).filter_by(user_id="u1", title="You can read but not post for a time").count() == 1
    assert client.post(u, headers=admin, json={"action": "unquiet", "reason": "Looked at again"}).status_code == 200 and until() is None

def test_what_is_mine_stays_while_a_part_is_off(client, admin, riya, monkeypatch):
    end = M.now_ms() + 9 * 86_400_000
    assert client.post("/admin/access/grants", headers=admin, json={"subject": "user", "subjectId": "usr_riya", "feature": "moodTimeline", "model": "free", "endAt": end, "reason": "A thank you"}).status_code == 200
    def mine():
        from app.cache import cache
        cache.clear(); d = client.get("/me/access", headers=riya).json(); return next(i for i in d["items"] if i["feature"] == "moodTimeline"), d
    monkeypatch.setitem(BASE["features"], "moodTimeline", False)
    i, d = mine(); assert isinstance(d["groups"], list)
    if i["why"] == "switch_off": assert i["kept"] and i["endsAt"] == end and not i["allowed"]
    monkeypatch.setitem(BASE["features"], "accountCard", False); i, d = mine(); assert "groups" not in d and "kept" not in i      # OFF: as before

def test_one_number_finds_one_record_for_whom_it_is(client, admin):
    with SessionLocal() as db:
        if not db.get(M.Order, "ord_find1"): db.add(M.Order(id="ord_find1", user_id="usr_riya", kind="tip", ref_id="x", amount=100, provider="test", provider_ref="pay_find1"))
        r = db.get(M.User, "usr_riya"); r.state = "KA"; db.commit()
    find = lambda h, q: client.get("/admin/exact", params={"q": q}, headers=h).json().get("items")
    for q in ("ord_find1", "pay_find1"): assert [(x["kind"], x["id"], x["desk"]) for x in find(admin, q)] == [("record", "ord_find1", "money")]
    h, uid = staff(client, "u5@demo.vibeloop.app", "support"); assert find(h, "ord_find1") == []
    h, uid = staff(client, "u5@demo.vibeloop.app", "finance_admin"); assert len(find(h, "ord_find1")) == 1
    with SessionLocal() as db: kv_put(db, "staff_scope", uid, {"zones": ["TN"]}); db.commit()
    assert find(h, "ord_find1") == []

def test_a_coupon_is_found_by_its_whole_code(client, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "adminFindById", True); from app.cache import cache; cache.clear()
    with SessionLocal() as db: kv_put(db, "coupon", "FINDME20", {"endedAt": None}); db.commit()
    find = lambda h, q: client.get("/admin/exact", params={"q": q}, headers=h).json().get("items")      # noqa: E731
    assert [(x["id"], x["desk"]) for x in find(admin, "findme20")] == [("FINDME20", "coupons")] and find(admin, "FINDME") == [] and find(admin, "sbk_nothing") == []
    h, _ = staff(client, "u5@demo.vibeloop.app", "support"); assert find(h, "FINDME20") == []
    with SessionLocal() as db: db.delete(db.get(M.KV, ("coupon", "FINDME20"))); db.commit()

def test_the_people_list_by_group_plan_and_check(client, admin):
    g = lambda **k: client.get("/admin/users", params=k, headers=admin)
    assert g(group="creator:*").status_code == 200 and all(x["role"] == "creator" for x in g(group="creator:*").json()) and g(group="club:red").status_code == 400
    assert g(plan="plan_none").json() == [] and g(checked=True).status_code == 200
