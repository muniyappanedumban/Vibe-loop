"""The Shop desks of the admin: OFF, rights, places, reasons, history, and where a service is open."""
import pytest
from app import models as M, shop_admin as SA
from app.config_resolver import BASE
from app.db import SessionLocal
from app.geo_india import GeoDistrict, ensure_seed
from app.kvutil import kv_put
from tests.test_v6 import u  # noqa: F401
R = "checked for the test"; DPI, MDU = "TN:dharmapuri", "KA:test-mysuru"

@pytest.fixture
def stores(monkeypatch):
    rows = {"s1": ("Kaveri Foods", "TN", DPI), "s2": ("Selvi Weaves", "TN", "TN:chennai"), "s3": ("Mysuru Silk", "KA", MDU)}; did = []; rule = {"days": None}
    monkeypatch.setattr(SA, "DESKS", {"history": SA.DESKS["history"]})      # the other desks have tests of their own
    monkeypatch.setattr(SA, "TILES", [])
    @SA.desk("sellers", "Sellers", area="shop_stores")
    def read(db, a, q):
        return {"head": ["Store"], "rows": [{"id": k, "cells": [n]} for k, (n, s, d) in rows.items() if q.where.covers(s, d) and q.q.lower() in n.lower()],
                "settings": [{"key": "days", "name": "Days to answer", "kind": "number", "value": rule["days"]}, {"key": "person", "name": "A person decides", "kind": "switch", "value": True, "locked": True}]}
    @SA.one("sellers")
    def one(db, a, rid): return {"title": rows[rid][0], "place": {"state": rows[rid][1], "district": rows[rid][2]}, "actions": [{"key": "yes", "name": "Yes"}]} if rid in rows else None
    @SA.act("sellers")
    def act(db, a, rid, action, reason, values): did.append((rid, action)); return {"said": "Opened"}
    @SA.save("sellers")
    def save(db, a, values): rule.update(values)
    @SA.tile
    def tile(db, a, w): return {"name": "Stores", "value": sum(w.covers(s, d) for _, s, d in rows.values()), "desk": "sellers"}
    return did

def on(monkeypatch, *keys):
    for k in ("shop", *keys): monkeypatch.setitem(BASE["features"], k, True)

@pytest.fixture
def city(client, admin, riya):
    """Riya looks after the stores of Dharmapuri only."""
    with SessionLocal() as db:
        ensure_seed(db); me = client.get("/me", headers=riya).json()["id"]; p = db.get(M.User, me); was = p.role
        if not db.get(GeoDistrict, MDU): db.add(GeoDistrict(id=MDU, state_code="KA", name="Test Mysuru"))
        p.role = "custom"; kv_put(db, "custom_role", "def:city_manager", {"label": "City manager", "perms": ["shop_stores.read", "shop_stores.write"], "groups": []}); kv_put(db, "custom_role", f"user:{me}", {"name": "city_manager"})
        kv_put(db, "staff_scope", me, {"zones": ["TN"], "districts": [DPI]}); db.commit()
    yield me
    with SessionLocal() as db:
        db.get(M.User, me).role = was
        for k in (("custom_role", "def:city_manager"), ("custom_role", f"user:{me}"), ("staff_scope", me)): db.delete(db.get(M.KV, k))
        db.commit()

def test_everything_starts_off():
    assert all(BASE["features"][k] is False for k in ("shop", *SA.PARTS)) and not set(SA.SERVICES) - set(SA.PARTS)

def test_desks_open_with_the_shop(client, admin, riya, stores, monkeypatch):
    h = client.get("/admin/shop", headers=admin).json(); assert h["on"] is False and {d["key"] for d in h["desks"]} == {"history"} and h["tiles"] == []
    assert client.get("/admin/shop/desks/sellers", headers=admin).status_code == 404 and client.get("/admin/shop", headers=riya).status_code == 403
    on(monkeypatch); h = client.get("/admin/shop", headers=admin).json(); assert h["on"] and [d["key"] for d in h["desks"]] == ["sellers", "history"] and h["tiles"][0]["value"] == 3
    r = client.get("/admin/shop/desks/sellers?q=kav", headers=admin).json(); assert [x["cells"] for x in r["rows"]] == [["Kaveri Foods"]] and r["canChange"]
    assert client.get("/admin/shop/desks/nothing", headers=admin).status_code == 404 and client.get("/admin/shop/desks/sellers", headers=riya).status_code == 403

def test_a_button_needs_a_reason_and_is_kept(client, admin, stores, monkeypatch):
    on(monkeypatch); p = "/admin/shop/desks/sellers/s1"
    assert client.post(p, headers=admin, json={"action": "yes", "reason": "ok"}).status_code == 422 and client.post(p, headers=admin, json={"action": "no", "reason": R}).status_code == 409 and stores == []
    assert client.post(p, headers=admin, json={"action": "yes", "reason": R}).json() == {"said": "Opened"} and stores == [("s1", "yes")]
    h = client.get("/admin/shop/desks/history?q=s1", headers=admin).json(); assert any(R in c["cells"][2] for c in h["rows"])
    s = "/admin/shop/desks/sellers"
    assert client.put(s, headers=admin, json={"values": {"person": False}, "reason": R}).status_code == 400 and client.put(s, headers=admin, json={"values": {"x": 1}, "reason": R}).status_code == 400
    assert client.put(s, headers=admin, json={"values": {"days": 7}, "reason": R}).status_code == 200 and client.get(s, headers=admin).json()["settings"][0]["value"] == 7

def test_a_city_manager_sees_one_city(client, admin, riya, stores, city, monkeypatch):
    on(monkeypatch); s = "/admin/shop/desks/sellers"
    with SessionLocal() as db:
        from app.user_app import setting
        if not setting(db, "security.granularRoles", db.get(M.User, city)): pytest.skip("staff roles are off here")
    h = client.get("/admin/shop", headers=riya).json(); assert [d["key"] for d in h["desks"]] == ["sellers"] and h["tiles"][0]["value"] == 1 and not h["switches"]
    assert [x["id"] for x in client.get(s, headers=riya).json()["rows"]] == ["s1"]
    assert client.get(f"{s}?state=KA", headers=riya).status_code == 403 and client.get(f"{s}?state=TN&district=TN:chennai", headers=riya).status_code == 403 and client.get(f"{s}?state=TN", headers=riya).status_code == 200
    assert client.get(f"{s}/s1", headers=riya).status_code == 200 and client.get(f"{s}/s2", headers=riya).status_code == client.get(f"{s}/s3", headers=riya).status_code == 404
    assert client.post(f"{s}/s2", headers=riya, json={"action": "yes", "reason": R}).status_code == 404 and stores == []
    assert client.put(s, headers=riya, json={"values": {"days": 3}, "reason": R}).status_code == 403
    assert client.get("/admin/shop/places", headers=riya).status_code == 403 and client.get("/admin/shop/desks/history", headers=riya).status_code == 403

def test_where_a_service_is_open(client, admin, riya):
    P = "/admin/shop/places/"; put = lambda k, **v: client.put(P + k, headers=admin, json={"values": v, "reason": R})
    with SessionLocal() as db:
        ensure_seed(db); assert not SA.open_at(db, "shopQuick", "TN", DPI) and SA.open_at(db, "shopRewards", "TN", DPI) and not SA.open_at(db, "nothing")
    try:
        assert put("TN", shopQuick=True).status_code == 200 and put(DPI, shopQuick=False, shopRewards=False).status_code == 200 and put("store:st_9", shopQuick=False).status_code == 200
        with SessionLocal() as db:
            assert SA.open_at(db, "shopQuick", "TN") and not SA.open_at(db, "shopQuick", "TN", DPI) and SA.open_at(db, "shopQuick", "TN", "TN:chennai") and not SA.open_at(db, "shopQuick", "KA", MDU)
            assert not SA.open_at(db, "shopQuick", "TN", "TN:chennai", "st_9") and not SA.open_at(db, "shopRewards", "TN", DPI)
        assert put(DPI, shopQuick=None, shopRewards=None).json()["now"]["shopQuick"] is True and put("TN", nope=True).status_code == 400 and put("TN:nowhere", shopQuick=True).status_code == 404 and put("xx", shopQuick=True).status_code == 404
        assert client.put(P + "TN", headers=riya, json={"values": {"shopQuick": True}, "reason": R}).status_code == 403
        rows = {p["key"]: p for p in client.get("/admin/shop/places", headers=admin).json()["places"]}; assert {"IN", "TN"} <= set(rows) and DPI not in rows and rows["IN"]["now"]["shopQuick"] is False
        assert DPI in {p["key"] for p in client.get("/admin/shop/places?q=dharma", headers=admin).json()["places"]}
    finally:
        for k in ("TN", DPI): put(k, shopQuick=None, shopRewards=None)
        put("store:st_9", shopQuick=None)

def test_a_part_needs_the_shop_its_switch_and_its_place(client, admin, riya, monkeypatch):
    with SessionLocal() as db:
        me = db.get(M.User, client.get("/me", headers=riya).json()["id"]); monkeypatch.setitem(BASE["features"], "shopRewards", True); assert not SA.on(db, me, "shopRewards") and not SA.live(db, "shopRewards")
        on(monkeypatch); assert SA.on(db, me, "shopRewards") and SA.live(db, "shopRewards") and not SA.on(db, me, "shopQuick") and not SA.live(db, "shopQuick")

def test_one_list_of_parts(client, admin):
    p = client.get("/admin/shop/parts", headers=admin).json(); assert [x["key"] for x in p["parts"]] == ["shop", *SA.PARTS] and not any(x["on"] for x in p["parts"]) and len(p["must"]) == len(SA.MUST)

def test_districts_of_a_staff_member(client, admin, city):
    s = f"/admin/staff/{city}/scope"; b = {"modules": [], "reason": R}
    assert client.put(s, headers=admin, json={**b, "zones": [], "districts": [DPI]}).json()["zones"] == ["TN"]
    assert client.put(s, headers=admin, json={**b, "zones": ["TN"]}).json()["districts"] == [DPI] and client.put(s, headers=admin, json={**b, "zones": ["KA"]}).json()["districts"] == []
    assert client.put(s, headers=admin, json={**b, "zones": [], "districts": ["TN:nowhere"]}).status_code == 400


def test_a_role_and_its_places_are_one_save(client, admin, riya):
    """Role and places together; nobody stands with all of India in between; only the owner gives one."""
    uid = client.get("/me", headers=riya).json()["id"]; url = f"/admin/shop/staff/{uid}"; body = {"role": "shop_manager", "states": ["TN"], "districts": [], "reason": "State manager"}
    assert client.put(url, headers=riya, json=body).status_code in (401, 403, 404)
    for bad in ({"role": "owner"}, {"states": ["ZZ"]}, {"districts": ["TN:nowhere"]}): assert client.put(url, headers=admin, json={**body, **bad}).status_code == 400
    with SessionLocal() as db: before = db.get(M.User, uid).role
    try:
        assert client.put(url, headers=admin, json=body).status_code == 200
        r = client.get("/admin/shop/staff", headers=admin).json(); me = next(p for p in r["people"] if p["id"] == uid)
        assert me["role"] == "Shop manager" and me["places"] == ["Tamil Nadu"] and me["shop_stores"] and me["shop_help"] and not me["shop_money"] and not me["config"] and r["canGive"]
    finally:
        with SessionLocal() as db:
            db.get(M.User, uid).role = before
            for k in (("custom_role", f"user:{uid}"), ("staff_scope", uid), ("custom_role", "def:shop_manager")):
                if x := db.get(M.KV, k): db.delete(x)
            db.commit()


def test_the_reviews_desk(client, admin, riya, city, monkeypatch):
    """A city's staff see only its stores' reviews; taking one down tells the person, closes the reports and keeps the stars."""
    from app.models_shop import ShopItem, ShopStore
    on(monkeypatch, "shopReviews"); url = "/admin/shop/desks/reviews"
    with SessionLocal() as db:
        p = db.get(M.KV, ("custom_role", "def:city_manager")); p.value = {**p.value, "perms": ["shop_help.read", "shop_help.write"]}
        me = client.get("/me", headers=admin).json()["id"]
        for i, d in (("1", DPI), ("2", "TN:chennai")):
            db.add_all([ShopStore(id=f"t_st{i}", owner_id=me, name=f"Store {i}", state="open", state_code="TN", district=d), M.Product(id=f"t_pr{i}", creator_id=me, title=f"Batter {i}", price=4500)]); db.flush()
            db.add_all([ShopItem(product_id=f"t_pr{i}", store_id=f"t_st{i}", state="live"), M.Review(id=f"t_rv{i}", type="product", author_id=city, target_id=f"t_pr{i}", rating=2, text="Not fresh")])
        db.add(M.Report(id="t_rp1", reporter_id=me, target="review:t_rv1", reason="Not true")); db.commit()
    try:
        ids = lambda h, tab: [x["id"] for x in client.get(f"{url}?tab={tab}", headers=h).json()["rows"] if x["id"].startswith("t_rv")]  # noqa: E731
        assert set(ids(admin, "all")) == {"t_rv1", "t_rv2"} and ids(riya, "all") == ["t_rv1"] and ids(admin, "reported") == ["t_rv1"] and ids(admin, "waiting") == []
        assert client.get(f"{url}/t_rv2", headers=riya).status_code == 404
        one = client.get(f"{url}/t_rv1", headers=riya).json(); assert [x["key"] for x in one["actions"]] == ["hide", "keep"]
        assert client.post(f"{url}/t_rv1", headers=riya, json={"action": "hide", "reason": "Not about the product"}).status_code == 200
        assert ids(admin, "hidden") == ["t_rv1"] and ids(admin, "reported") == []
        with SessionLocal() as db: r = db.get(M.Review, "t_rv1"); assert (r.status, r.rating) == ("hidden", 2) and db.scalar(__import__("sqlalchemy").select(M.Notice.id).where(M.Notice.user_id == city, M.Notice.title == "Your review was taken down"))
    finally:
        with SessionLocal() as db:
            for m, ks in ((M.Report, ["t_rp1"]), (M.Review, ["t_rv1", "t_rv2"]), (ShopItem, ["t_pr1", "t_pr2"]), (M.Product, ["t_pr1", "t_pr2"]), (ShopStore, ["t_st1", "t_st2"])):
                for k in ks:
                    if x := db.get(m, k): db.delete(x)
                db.flush()
            db.commit()


def test_a_normal_account_is_refused_at_the_door(client, riya, stores):
    """All four desk addresses, for a desk that is there and one that isn't."""
    for key in ("sellers", "nothing-here"):
        url = f"/admin/shop/desks/{key}"
        for r in (client.get(url, headers=riya), client.get(f"{url}/s1", headers=riya), client.put(url, headers=riya, json={"values": {"days": 3}, "reason": R}), client.post(f"{url}/s1", headers=riya, json={"action": "yes", "reason": R})): assert r.status_code == 403
    assert stores == []


def test_the_courier_list(client, admin, monkeypatch):
    """Starts off; a wrong page or days are refused; the closest rule wins; the chat orders' list follows; a name written before stays."""
    from app import shop_couriers as C, shop_shipping as SS
    on(monkeypatch); url = "/admin/shop/desks/couriers"; put = lambda rid, action, **v: client.post(f"{url}/{rid}", headers=admin, json={"action": action, "reason": R, "values": v})  # noqa: E731
    def wipe():
        with SessionLocal() as db:
            for k in ("courierList", "shipping"):
                if x := db.get(M.KV, ("shop", k)): db.delete(x)
            db.commit()
    wipe()
    try:
        with SessionLocal() as db: kv_put(db, "shop", "shipping", {"couriers": ["Old One"], "kycRequired": True}); db.commit(); assert [c["id"] for c in C.couriers(db)] == ["old-one"]
        good = dict(name="Test Post", form="AA999999999AA", page="https://post.example.in/t?n={number}", stateFrom=2, stateTo=3)
        for bad in ({"page": "http://post.example.in/{number}"}, {"page": "https://{number}.example.in/"}, {"form": "(a+)+$"}, {"stateFrom": 5}, {"stateTo": None}, {"name": "x"}, {"more": 1}): assert put("new", "add", **{**good, **bad}).status_code == 422, bad
        assert put("new", "add", **good).status_code == 200 and put("new", "add", **good).status_code == 409
        with SessionLocal() as db: assert [c["id"] for c in C.couriers(db, "TN", DPI)] == ["old-one"]
        assert put("test-post", "place", where="TN", to="on").status_code == 200 and put("test-post", "place", where=DPI, to="off").status_code == 200 and put("test-post", "place", where="store:none", to="on").status_code == 422
        with SessionLocal() as db:
            assert len(C.couriers(db, "TN", "TN:chennai")) == 2 and len(C.couriers(db, "TN", DPI)) == 1 and SS.settings(db)["couriers"] == ["Old One"]
            c = next(c for c in C.couriers(db, "TN") if c["id"] == "test-post"); assert c["daysState"] == [2, 3] and c["daysIndia"] is None and C.number_ok(c, "AB123456789IN") and not C.number_ok(c, "123") and C.page_of(c, "AB123456789IN") == "https://post.example.in/t?n=AB123456789IN" and C.page_of(c, "../x") is None
        assert put("test-post", "everyone").status_code == 200
        with SessionLocal() as db: s = SS.settings(db); assert s["couriers"] == ["Old One", "Test Post"] and s["kycRequired"] is True
        assert put("old-one", "remove").status_code == 200
        with SessionLocal() as db: assert SS.settings(db)["couriers"] == ["Test Post"] and [c["id"] for c in C.couriers(db)] == ["test-post"]
    finally: wipe()


def test_a_file_of_a_desk(client, admin, riya, stores, city, monkeypatch):
    """The same rights and places as the desk; a cell can't become a formula."""
    on(monkeypatch); d = SA.DESKS["sellers"]; old = d.read
    d.read = lambda db, a, q: {"head": ["Store", "Sold", "On"], "rows": [{"id": i, "cells": [n, {"paise": 4950}, True]} for i, n, s, x in (("a", "=HYPERLINK(1)", "TN", DPI), ("b", "Salem", "TN", "TN:chennai")) if q.where.covers(s, x)], "next": None}
    try:
        r = client.get("/admin/shop/files/sellers.csv", headers=admin); t = r.text.lstrip("﻿").splitlines(); assert t[0] == "Store,Sold,On" and len(t) == 3 and not t[1].startswith("=") and t[2] == "Salem,49.50,On" and "no-store" in r.headers["cache-control"]
        assert len(client.get("/admin/shop/files/sellers.csv", headers=riya).text.splitlines()) == 2 and client.get("/admin/shop/files/history.csv", headers=riya).status_code == 403
    finally: d.read = old
