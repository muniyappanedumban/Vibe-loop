"""Finding food (shopFoodFind, OFF): cuisines, the food mark, open now, places to collect from; and that OFF changes nothing."""
import pytest
from app import models_shop as S, shop_admin as SA
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_lock
from tests.test_shop_orders import ok, shop  # noqa: F401
AT = "lat=12.98&lng=77.6&km=5"

@pytest.fixture
def food(shop, monkeypatch):
    for p in ("shopFoodFind", "shopNear", "shopMenu", "shopSelfPickup"): monkeypatch.setitem(BASE["features"], p, True)
    return shop
def near(x, more="", h=None): return [s["id"] for s in ok(x.c.get(f"/shop/near?{AT}{more}", headers=h or x.buyer))["items"]]
def dishes(x, more): return {i["id"] for i in ok(x.c.get(f"/shop/search?{more}", headers=x.buyer))["items"]}
def mark(x, pid, veg): return ok(x.c.put(f"/shop/stores/{x.sid}/products/{pid}/more", headers=x.seller, json={"veg": veg}))
def change(x, **v):
    with SessionLocal() as db:
        s = db.get(S.ShopStore, x.sid)
        for k, y in v.items(): setattr(s, k, y)
        db.commit()

def test_off_is_as_before(shop):
    x = shop; r = ok(x.c.get(f"/shop/near?{AT}", headers=x.buyer))["items"]; assert [s["id"] for s in r] == [x.sid] and "cuisines" not in r[0] and "collect" not in r[0]
    for path in (f"/shop/near?{AT}&food=1", f"/shop/near?{AT}&open=1", f"/shop/near?{AT}&way=collect", "/shop/search?veg=veg", "/shop/search?cuisine=tamil", "/shop/cuisines"): assert x.c.get(path, headers=x.buyer).status_code == 404, path
    assert x.c.put(f"/shop/stores/{x.sid}/cuisines", headers=x.seller, json={"ids": []}).status_code == 404 and dishes(x, "") == {x.rice, x.dal}

def test_a_store_chooses_and_is_found(food):
    x = food; u = f"/shop/stores/{x.sid}/cuisines"; assert near(x) == [x.sid] and near(x, "&food=1") == []      # a grocery without food
    assert x.c.put(u, headers=x.other, json={"ids": ["tamil"]}).status_code == 404 and x.c.get(u, headers=x.other).status_code == 404 and x.c.put(u, headers=x.seller, json={"ids": ["nobody-has-this"]}).status_code == 422 and x.c.put(u, headers=x.seller, json={"ids": ["tamil"] * 6}).status_code == 422
    assert ok(x.c.put(u, headers=x.seller, json={"ids": ["tamil", "sweets", "tamil"]}))["mine"] == ["tamil", "sweets"]
    assert near(x, "&food=1") == near(x, "&cuisine=sweets") == [x.sid] and near(x, "&cuisine=kerala") == [] and dishes(x, "cuisine=tamil") == {x.rice, x.dal} and dishes(x, "cuisine=kerala") == set()
    assert ok(x.c.get(f"/shop/stores/{x.sid}", headers=x.buyer))["cuisines"] == ["Tamil", "Sweets"]
    ok(x.c.patch(f"/shop/stores/{x.sid}", headers=x.seller, json={"settings": {"busyMin": 15}})); assert ok(x.c.get(u, headers=x.seller))["mine"] == ["tamil", "sweets"]      # other settings leave it alone
    assert x.c.get(f"/shop/near?{AT}&cuisine=%25", headers=x.buyer).status_code == 422

def test_the_words_find_a_place_or_a_dish(food): x = food; assert near(x, "&q=selvi") == near(x, "&q=RICE") == [x.sid] and near(x, "&q=pizza") == [] and near(x, "&q=%25") == []

def test_the_mark_is_what_the_store_said(food):
    x = food; assert dishes(x, "veg=veg") == set() and near(x, "&veg=veg") == []      # no mark: never called vegetarian
    mark(x, x.dal, "veg"); mark(x, x.rice, "nonveg"); assert dishes(x, "veg=veg") == {x.dal} and dishes(x, "veg=nonveg") == {x.rice} and dishes(x, "veg=egg") == set() and near(x, "&veg=veg") == [x.sid] and near(x, "&veg=egg") == []
    mark(x, x.rice, None)
    for say, veg in (("Not vegetarian", "nonveg"), ("Vegetarian", "veg"), ("Egg", "egg")):
        with SessionLocal() as db: db.get(S.ShopItem, x.rice).details = [{"name": "Vegetarian?", "value": say}]; db.commit()
        assert x.rice in dishes(x, f"veg={veg}") and all(x.rice not in dishes(x, f"veg={v}") for v in {"veg", "egg", "nonveg"} - {veg}), say
    assert dishes(x, f"store={x.sid}&veg=veg") == {x.dal}

def test_open_now(food):
    x = food; assert near(x, "&open=1") == [x.sid]; change(x, hours={}); assert near(x, "&open=1") == [] and near(x) == [x.sid]

def test_collect_near_me(food, monkeypatch):
    x = food; r = ok(x.c.get(f"/shop/near?{AT}&way=collect", headers=x.buyer))["items"]; assert r[0]["id"] == x.sid and r[0]["collect"] == {"open": True, "why": None}
    change(x, hours={}); r = ok(x.c.get(f"/shop/near?{AT}&way=collect", headers=x.buyer))["items"]; assert r[0]["collect"]["open"] is False and "closed" in r[0]["collect"]["why"] and near(x, "&way=collect&open=1") == []
    with SessionLocal() as db: kv_lock(db, SA.AREA_NS, f"store:{x.sid}", {}).value = {"shopSelfPickup": False}; db.commit()
    assert near(x, "&way=collect") == []      # the admin closed collecting at this store
    with SessionLocal() as db: kv_lock(db, SA.AREA_NS, f"store:{x.sid}", {}).value = {}; db.commit()
    assert near(x, "&way=collect") == [x.sid]; change(x, order_ways=["outside"]); assert near(x, "&way=collect") == []; change(x, order_ways=["loopvib"], services=["quick"]); assert near(x, "&way=collect") == []

def test_places_that_take_bookings(food, monkeypatch):
    x = food; assert near(x, "&way=table") == []
    with SessionLocal() as db: s = db.get(S.ShopStore, x.sid); s.settings = {**(s.settings or {}), "booking": {"on": True, "services": []}}; db.commit()
    assert near(x, "&way=table") == []; monkeypatch.setitem(BASE["features"], "shopBookings", True); assert near(x, "&way=table") == [x.sid]

def test_one_store_can_be_left_out(food):
    x = food; ok(x.c.put(f"/shop/stores/{x.sid}/cuisines", headers=x.seller, json={"ids": ["tamil"]}))
    with SessionLocal() as db: kv_lock(db, SA.AREA_NS, f"store:{x.sid}", {}).value = {"shopFoodFind": False}; db.commit()
    assert near(x, "&food=1") == [] and near(x) == [x.sid] and "cuisines" not in ok(x.c.get(f"/shop/stores/{x.sid}", headers=x.buyer))

def test_the_admins_list(food):
    x = food; d = "/admin/shop/desks/cuisines"; put = lambda v, code=200: ok(x.c.put(d, headers=x.admin, json={"values": {"add": v}, "reason": "for the test"}), code); do = lambda rid, action, code=200, **v: ok(x.c.post(f"{d}/{rid}", headers=x.admin, json={"action": action, "reason": "for the test", "values": v}), code)
    put("Kongu Nadu"); put("kongu nadu", 409); put("x", 422); assert x.c.get(d, headers=x.buyer).status_code in (401, 403)
    ok(x.c.put(f"/shop/stores/{x.sid}/cuisines", headers=x.seller, json={"ids": ["kongu-nadu"]})); assert [r["cells"] for r in ok(x.c.get(f"{d}?q=kongu", headers=x.admin))["rows"]] == [["Kongu Nadu", 1]]
    do("kongu-nadu", "change", name="Kongu"); do("kongu-nadu", "change", 409, name="Tamil"); assert ok(x.c.get(f"/shop/stores/{x.sid}", headers=x.buyer))["cuisines"] == ["Kongu"]
    do("kongu-nadu", "hide"); assert "cuisines" not in ok(x.c.get(f"/shop/stores/{x.sid}", headers=x.buyer)) and "kongu-nadu" not in {c["id"] for c in ok(x.c.get("/shop/cuisines", headers=x.buyer))["items"]}
    do("kongu-nadu", "show"); assert near(x, "&cuisine=kongu-nadu") == [x.sid]

def test_the_place_is_not_kept(food):
    x = food; near(x, "&food=1&way=collect")
    with SessionLocal() as db:
        from sqlalchemy import select
        from app import models as M
        assert not [r.key for r in db.scalars(select(M.KV)) if "12.98" in str(r.value) and r.ns != "shop_area"]
