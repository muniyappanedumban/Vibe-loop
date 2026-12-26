"""All bookings in one list (features.bookingDesk, OFF): the same words for every kind, search, filters, rights, places, the file, numbers from real rows only, and the zone kept once."""
import pytest
from sqlalchemy import select
from app import bookings_all as BA, models as M, models_lift as L, models_shop as S
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from tests.test_shop_orders import buy, k, ok, put, shop      # noqa: F401
from tests.test_v6 import u

ROLE = {"by": "t"}
def me(c, h): return ok(c.get("/me", headers=h))["id"]
def staff(h_id, perms, scope=None):
    """Gives a person a role of these rights; returns how to undo it."""
    with SessionLocal() as db:
        p = db.get(M.User, h_id); was = p.role; p.role = "custom"; kv_put(db, "custom_role", "def:bk_test", {"label": "x", "perms": perms, "groups": []}); kv_put(db, "custom_role", f"user:{h_id}", {"name": "bk_test"})
        if scope: kv_put(db, "staff_scope", h_id, scope)
        db.commit()
    def undo():
        with SessionLocal() as db:
            db.get(M.User, h_id).role = was
            for key in (("custom_role", "def:bk_test"), ("custom_role", f"user:{h_id}"), ("staff_scope", h_id)):
                if r := db.get(M.KV, key): db.delete(r)
            db.commit()
    return undo

@pytest.fixture
def desk(shop, monkeypatch):      # noqa: F811
    """A shop order, a table at a restaurant in Tamil Nadu, a planned ride, a lift parcel and a parcel by post."""
    monkeypatch.setitem(BASE["features"], "bookingDesk", True); x = shop; now = M.now_ms(); ok(put(x, x.rice, 1)); x.order = buy(x); bid = me(x.c, x.buyer)
    with SessionLocal() as db:
        from app.geo_india import ensure_seed
        ensure_seed(db); s = S.ShopStore(owner_id=me(x.c, x.seller), name="Ponni Mess", kind="restaurant", state="open", state_code="TN", district="TN:dharmapuri", lat=12.1, lng=78.1, address="secret door 7"); db.add(s); db.flush(); x.mess = s.id
        b = S.ShopBooking(store_id=s.id, user_id=bid, key=k(), what="Table", from_at=now + 7_200_000, people=4, state="yes"); r = L.LiftOrder(number="LF-TEST2-" + str(now)[-6:], person_id=bid, key=k(), service="auto", state="booked", km=4, later_at=now + 9_000_000, begin_at=now + 9_000_000, end_at=now + 10_000_000, from_name="Bus stand", to_name="Hospital", from_lat=12.1, from_lng=78.1, state_code="TN", district="TN:dharmapuri", price=9000, exact_enc="x")
        db.add_all([b, r]); db.flush(); kv_put(db, "shopparcel", f"{bid}:pcTEST", {"state": "way", "at": now, "way": "post", "name": "Books", "price": 4000, "place": ["TN", "TN:dharmapuri"]}); db.commit(); x.table, x.ride, x.bid = b.id, r.id, bid
    yield x
    with SessionLocal() as db:
        if z := db.get(M.KV, ("shopparcel", f"{bid}:pcTEST")): db.delete(z)
        for m, i in ((S.ShopBooking, x.table), (L.LiftOrder, x.ride)): db.delete(db.get(m, i))
        db.commit(); db.delete(db.get(S.ShopStore, x.mess)); db.commit()

def get(x, q="", h=None, code=200): return ok(x.c.get(f"/admin/bookings{q}", headers=h or x.admin), code)

def test_off_is_gone(client, admin):
    assert BASE["features"]["bookingDesk"] is False
    for p in ("", ".csv", "/numbers", "/words", "/one?kind=ride&id=x"): assert client.get(f"/admin/bookings{p}", headers=admin).status_code == 404, p

def test_every_kind_in_one_list(desk):
    x = desk; r = get(x, f"?q={x.order['number']}"); assert [(i["kind"], i["word"]) for i in r["rows"]] == [("shop", "pending")] and r["rows"][0]["store"]["name"] == "Selvi Foods" and r["count"] == 1
    mine = {i["kind"]: i for i in get(x, "?state=TN&sort=begins")["rows"] if i["id"] in (x.table, x.ride, f"{x.bid}:pcTEST")}; assert {i: v["word"] for i, v in mine.items()} == {"table": "confirmed", "ride": "assigned", "post": "transit"}
    assert mine["ride"]["amount"] == 9000 and mine["ride"]["later"] and not mine["post"]["later"]
    assert "secret door" not in str(get(x)) and "9876543210" not in str(get(x)) and "Lake Street" not in str(get(x))
    assert set(BA.WORDS) >= {w for v in BA.KINDS.values() for w in v.words.values()} and len(BA.WORDS) == 15

def test_find_and_filter(desk):
    x = desk; ids = lambda q: {i["id"] for i in get(x, q)["rows"]}      # noqa: E731
    assert x.table in ids("?q=ponni") and x.ride not in ids("?q=ponni") and x.table in ids("?kind=table") and ids("?kind=table&word=cancelled").isdisjoint({x.table}) and x.table in ids("?word=open") and x.table not in ids("?word=over")
    day = lambda n: __import__("datetime").datetime.fromtimestamp(M.now_ms() / 1000 + n * 86400, BA.IST).date().isoformat()      # noqa: E731
    assert x.ride in ids(f"?from={day(0)}&to={day(0)}") and x.ride not in ids(f"?to={day(-1)}") and x.ride in ids("?later=1&by=begins") and x.ride not in ids("?state=KA")
    get(x, "?kind=nothing", code=422); get(x, "?word=nothing", code=422); get(x, "?from=yesterday", code=422)
    a = get(x, "?limit=1"); b = get(x, f"?limit=1&after={a['next']}"); assert a["rows"][0]["id"] != b["rows"][0]["id"]
    up = [i["at"] for i in get(x, "?down=0")["rows"]]; assert up == sorted(up)

def test_one_and_its_links(desk):
    x = desk; r = get(x, f"/one?kind=ride&id={x.ride}"); assert r["links"][0]["href"].startswith("#/shop?desk=lift-now") and "exact" not in str(r); get(x, "/one?kind=ride&id=none", code=404)
    with SessionLocal() as db: o = M.Order(user_id=x.bid, kind="lift_fee", ref_id=x.ride, amount=500, provider="razorpay", status="paid", test_mode=False); db.add(o); db.flush(); db.get(L.LiftOrder, x.ride).pay_id = o.id; db.commit()
    assert get(x, f"/one?kind=ride&id={x.ride}")["payment"]["status"] == "paid"

def test_rights_and_places(desk):
    x = desk; h = x.other; uid = me(x.c, h); get(x, h=h, code=403)
    undo = staff(uid, ["shop_help.read"], {"zones": ["TN"], "districts": ["TN:dharmapuri"]})
    try:
        r = get(x, "?limit=100", h=h); kinds = {i["kind"] for i in r["rows"]}; assert x.ride in {i["id"] for i in r["rows"]} and "table" not in kinds and "post" not in kinds and "shop" not in kinds      # the store of the order is elsewhere
        get(x, "?state=KA", h=h, code=403); get(x, f"/one?kind=table&id={x.table}", h=h, code=404); assert "payment" not in get(x, f"/one?kind=ride&id={x.ride}", h=h); assert x.c.get("/admin/bookings.csv", headers=h).status_code == 403
        g = {i["name"] for i in get(x, "/numbers", h=h)["groups"]}; assert "Bookings, open now" in g and not any("Money" in n for n in g)
    finally: undo()

def test_the_file(desk):
    x = desk; r = x.c.get("/admin/bookings.csv?kind=table", headers=x.admin); assert r.status_code == 200 and "Ponni Mess" in r.text and "Confirmed" in r.text and "secret" not in r.text

def test_numbers_come_from_rows(desk, monkeypatch):
    x = desk; g = {i["name"]: {y["name"]: y["value"] for y in i["items"]} for i in get(x, "/numbers")["groups"]}; assert g["Bookings, open now"]["Table"] >= 1 and g["Bookings, open now"]["Travel"] in (None, 0) and g["Restaurants"]["Open"] >= 1 and g["Booked for later"]["Still to come"] >= 2
    with SessionLocal() as db: n = db.scalar(select(S.ShopSettlement.id).limit(1)); assert (g["Money, last 30 days"]["Settlements waiting"] is None) == (n is None)

def test_the_zone_is_kept_once(desk, monkeypatch):
    from app import config_resolver as R
    x = desk; zs = {"dpi": {"name": "Dharmapuri town", "shapes": [{"type": "circle", "lat": 12.1, "lng": 78.1, "km": 10}]}}; monkeypatch.setattr(R, "zones", lambda db: zs)
    with SessionLocal() as db: assert BA.stamp(db) >= 2; db.commit(); assert db.get(M.KV, ("order_zone", x.ride)).value["zone"] == "dpi"; assert BA.stamp(db) == 0
    assert {x.table, x.ride} <= {i["id"] for i in get(x, "?zone=dpi")["rows"]}; z = {i["zone"]: i for i in get(x, "/numbers")["zones"]}; assert z["Dharmapuri town"]["all"] >= 2
    zs["dpi"]["shapes"] = [{"type": "circle", "lat": 20, "lng": 78.1, "km": 10}]
    with SessionLocal() as db: assert BA.stamp(db) == 0 and db.get(M.KV, ("order_zone", x.ride)).value["zone"] == "dpi"; db.delete(db.get(M.KV, ("order_zone", x.ride))); db.delete(db.get(M.KV, ("order_zone", x.table))); db.commit()
