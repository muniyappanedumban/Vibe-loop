"""The live map before ordering: no name, no phone's place, no number of people below five, no time without real orders."""
import pytest
from app import location_gate as G, models as M, models_shop as S, shop_live as L
from app.config_resolver import BASE
from app.db import SessionLocal
from app.models_shop_drivers import ShopDriver
from tests.test_shop_orders import ok, shop  # noqa: F401
from tests.test_v6 import u

@pytest.fixture
def map_(shop, monkeypatch):  # noqa: F811
    from app.cache import cache
    for k in ("shopDrivers", "shopLiveMap", "trust", "trustVault"): monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr(G, "allowed", lambda db, u: True); cache.clear(); x = shop
    with SessionLocal() as db:
        ids = {k: ok(x.c.get("/me", headers=h))["id"] for k, h in (("a", u(x.c, "u2")), ("b", u(x.c, "u3")))}
        for i in ids.values(): db.merge(ShopDriver(user_id=i, state="open", vehicle="two", works=["stores"], allowed=["stores"], pin="560001", town="B", lat=12.97123, lng=77.59456, km=5, on_since=M.now_ms(), version=1))
        db.commit()
    x.ids = ids; return x
def live(x, **q): return ok(x.c.get("/shop/live", headers=x.buyer, params={"lat": 12.97, "lng": 77.59, **q}))

def test_off(shop): assert shop.c.get("/shop/live", headers=shop.buyer).status_code == 404  # noqa: F811

def test_free_people_without_a_name(map_):
    x = map_; r = live(x); assert r["free"] == 2 and set(r["drivers"][0]) == {"lat", "lng", "vehicle"} and r["drivers"][0]["lat"] == 12.972 and r["drivers"][0]["lng"] == 77.594
    assert [s["id"] for s in r["stores"]] == [x.sid] and r["stores"][0]["minutes"] is None and all(t["from"] is None for t in r["times"]) and not any(i in str(r) for i in x.ids.values())
    with SessionLocal() as db: db.get(ShopDriver, x.ids["a"]).on_since = None; db.get(ShopDriver, x.ids["b"]).store_id = x.sid; db.commit()
    assert live(x)["free"] == 0; assert live(x, lat=20, lng=80)["stores"] == []
    with SessionLocal() as db: from app.kvutil import kv_put; kv_put(db, "shop", "settings", {"liveDrivers": 0}); db.commit()
    r = live(x); assert r["free"] is None and r["drivers"] == []

def test_people_from_five_on(map_):
    x = map_; live(x); live(x); url = "/shop/live/interest?storeId=" + x.sid; assert ok(x.c.get(url, headers=x.seller))["people"] is None; assert x.c.get(url, headers=x.buyer).status_code == 404
    with SessionLocal() as db:
        s = db.get(S.ShopStore, x.sid); [L.looked(db, f"p{i}", s.lat, s.lng) for i in range(5)]; db.commit(); rows = db.query(M.KV).filter_by(ns="shoplook").all(); assert "p1" not in str([r.value for r in rows])
    assert ok(x.c.get(url, headers=x.seller))["people"] >= 5

def test_usual_times():
    m = 60_000; assert L.usual([20 * m] * 4, 5, m) is None and L.usual([n * m for n in (1, 18, 20, 22, 24, 25, 26, 27, 30, 400)], 5, m) == (18, 30)

def notes(uid):
    with SessionLocal() as db: return [n.title for n in db.query(M.Notice).filter_by(user_id=uid).order_by(M.Notice.at)]
def setn(**v):
    from app.kvutil import kv_put
    with SessionLocal() as db: kv_put(db, "shop", "settings", v); db.commit()
def ring_all():
    with SessionLocal() as db: return L.alerts(db)

def test_a_buyer_is_told_once(map_):
    x = map_; me = ok(x.c.get("/me", headers=x.buyer))["id"]; assert live(x)["tell"] is False
    assert ok(x.c.post("/shop/live/tell", headers=x.buyer, json={"on": True}))["tell"] and live(x)["tell"]; assert ring_all() == 0      # the admin hasn't turned it on
    setn(liveTellBuyers=1); assert ring_all() == 1 and "Quick is ready again" in notes(me) and not live(x)["tell"] and ring_all() == 0
    ok(x.c.post("/shop/live/tell", headers=x.buyer, json={"on": True})); assert ring_all() == 0      # once a day at most; still asked
    assert live(x)["tell"] and not ok(x.c.post("/shop/live/tell", headers=x.buyer, json={"on": False}))["tell"]

def test_a_store_and_a_driver_are_told(map_):
    x = map_; me = ok(x.c.get("/me", headers=x.seller))["id"]; setn(liveTellStores=1, liveTellDrivers=1)
    with SessionLocal() as db: s = db.get(S.ShopStore, x.sid); la, ln = s.lat, s.lng; db.get(ShopDriver, x.ids["a"]).on_since = None; db.commit()
    for i in range(4):
        with SessionLocal() as db: L.looked(db, f"q{i}", la, ln, True); db.commit()
    assert ring_all() == 0
    with SessionLocal() as db: L.looked(db, "q9", la, ln, True); db.commit(); d = L.district_at(db, la, ln); n = L.could_not(db, d) if d else 5
    assert n == 5 and ring_all() == 2 and ring_all() == 0 and "5 people near you look at the shop" in notes(me) and "Your area is busy" in notes(x.ids["a"])

def test_the_admin_desk(map_, admin):
    """Counts by district, never a name; who sees what; a side that is off gets no number."""
    from app.geo_india import GeoPin
    x = map_; R = "checked for the test"; D = "/admin/shop/desks/live-map"; own = admin; ok(x.c.get(D, headers=own))      # the list of places is filled on the first look
    with SessionLocal() as db:
        s = db.get(S.ShopStore, x.sid); g = db.get(GeoPin, "560001"); d = s.district = g.district_id; s.state_code = g.state_code; db.commit()
    rows = {r["id"]: r["cells"] for r in ok(x.c.get(D, headers=own))["rows"]}; assert rows[d][1:3] == [1, "2, 0"] and "rules" in rows
    one = ok(x.c.get(f"{D}/{d}", headers=own)); assert "Fewer than can be said" in str(one["facts"]) and not any(i in str(one) for i in x.ids.values()) and len(one["table"]["rows"]) == 3
    with SessionLocal() as db: s = db.get(S.ShopStore, x.sid); [L.looked(db, f"p{i}", s.lat, s.lng) for i in range(6)]; db.commit()
    url = "/shop/live/interest?storeId=" + x.sid; assert ok(x.c.get(url, headers=x.seller))["people"] == 6 and "6" in str(ok(x.c.get(f"{D}/{d}", headers=own))["facts"][2])
    go = lambda **v: x.c.post(f"{D}/rules", headers=own, json={"action": "set", "reason": R, "values": v}); same = {"liveAgainS": 20, "liveDays": 90, "liveLeast": 5, "livePeople": 5}
    assert go(**same, liveDrivers=False, liveStores=False, liveJobs=True).status_code == 200, go(**same).text
    assert ok(x.c.get(url, headers=x.seller))["people"] is None and live(x)["free"] is None
    assert go(**{**same, "livePeople": 4}).status_code == 422 and x.c.get(D, headers=x.buyer).status_code in (401, 403)
    assert go(**same, liveDrivers=True, liveStores=True, liveJobs=True).status_code == 200      # as it was
>>=======

def test_the_admin_desk(map_, admin):
    """Counts by district, never a name; who sees what; a side that is off gets no number."""
    from app.geo_india import GeoPin
    x = map_; R = "checked for the test"; D = "/admin/shop/desks/live-map"; own = admin; ok(x.c.get(D, headers=own))      # the list of places is filled on the first look
    with SessionLocal() as db:
        s = db.get(S.ShopStore, x.sid); g = db.get(GeoPin, "560001"); d = s.district = g.district_id; s.state_code = g.state_code; db.commit()
    rows = {r["id"]: r["cells"] for r in ok(x.c.get(D, headers=own))["rows"]}; assert rows[d][1:3] == [1, "2, 0"] and "rules" in rows
    one = ok(x.c.get(f"{D}/{d}", headers=own)); assert "Fewer than can be said" in str(one["facts"]) and not any(i in str(one) for i in x.ids.values()) and len(one["table"]["rows"]) == 3
    with SessionLocal() as db: s = db.get(S.ShopStore, x.sid); [L.looked(db, f"p{i}", s.lat, s.lng) for i in range(6)]; db.commit()
    url = "/shop/live/interest?storeId=" + x.sid; assert ok(x.c.get(url, headers=x.seller))["people"] == 6 and "6" in str(ok(x.c.get(f"{D}/{d}", headers=own))["facts"][2])
    go = lambda **v: x.c.post(f"{D}/rules", headers=own, json={"action": "set", "reason": R, "values": v}); same = {"liveAgainS": 20, "liveDays": 90, "liveLeast": 5, "livePeople": 5}
    assert go(**same, liveDrivers=False, liveStores=False, liveJobs=True).status_code == 200, go(**same).text
    assert ok(x.c.get(url, headers=x.seller))["people"] is None and live(x)["free"] is None
    assert go(**{**same, "livePeople": 4}).status_code == 422 and x.c.get(D, headers=x.buyer).status_code in (401, 403)
    assert go(**same, liveDrivers=True, liveStores=True, liveJobs=True).status_code == 200      # as it was
>>>>>>> refs/keep/vl1-r23-shop2
