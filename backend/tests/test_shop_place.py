"""A store as a place: restaurants and cafes, pictures, stars, bookings on the first page, an area set by staff (five switches, all OFF)."""
from app import models as M, models_shop as S, shop_base as B, shop_zones as Z
from app.db import SessionLocal
from tests.test_shop_checks import desk, new, numbers, on, seller  # noqa: F401
from tests.test_shop_orders import ok, shop  # noqa: F401
from tests.test_v6 import upload_png as photo
FAR = {"lat": 13.03, "lng": 77.59, "pin": "560032"}      # about 7 km from the store

def put(x, urls, h=None, code=200): return ok(x.c.put(f"/shop/stores/{x.sid}/gallery", headers=h or x.seller, json={"urls": urls}), code)
def page(x, h=None): return ok(x.c.get(f"/shop/stores/{x.sid}", headers=h or x.buyer))
def place(x): return ok(x.c.get(f"/shop/stores/{x.sid}/place", headers=x.seller))
def today(x): return ok(x.c.get(f"/shop/stores/{x.sid}/today", headers=x.seller))
def reach(x):
    with SessionLocal() as db: return Z.why_not(db, db.get(S.ShopStore, x.sid), FAR)

def test_off_is_as_before(shop):
    x = shop; assert x.c.put(f"/shop/stores/{x.sid}/gallery", headers=x.seller, json={"urls": [x.pic]}).status_code == 404 and place(x) == {"gallery": None, "area": None}
    assert not {"gallery", "stars"} & set(page(x)) and not {"bookings", "stars"} & set(today(x)) and not {"restaurant", "cafe"} & {k["id"] for k in ok(x.c.get("/shop/store-kinds", headers=x.seller))}
    one = seller(x, x.sid); assert "pictures" not in one and not {"area", "area_out", "pictures_out"} & {a["key"] for a in one["actions"]}
    assert x.c.post(f"/admin/shop/desks/sellers/{x.sid}", headers=x.admin, json={"action": "area", "reason": "for the test", "values": {"km": 9}}).status_code >= 400 and reach(x) == Z.TOO_FAR

def test_restaurants_and_cafes(on):
    x = on("shopDineKinds"); got = {k["id"]: k for k in ok(x.c.get("/shop/store-kinds", headers=x.seller))}; assert got["restaurant"]["papers"] == got["cafe"]["papers"] == ["FSSAI"] and "part" not in got["cafe"]
    for kind in ("restaurant", "cafe"):
        s = new(x, kind=kind); papers = ok(x.c.get(f"/shop/stores/{s['id']}/papers", headers=x.seller))["papers"]; assert [p["how"] for p in papers if p["paper"] == "fssai"] == ["needed"], kind

def test_pictures(on):
    x = on("shopGallery"); a, b, c = x.pic, photo(x.c, x.seller), photo(x.c, x.seller); assert put(x, [a, b, a])["gallery"] == {"items": [a, b], "most": 10} and page(x)["gallery"] == [a, b]
    put(x, [a], x.buyer, 404); assert x.c.put(f"/shop/stores/{x.sid}/gallery", headers=x.seller, json={"urls": ["https://example.com/a.png"]}).status_code >= 400 and place(x)["gallery"]["items"] == [a, b]
    numbers(galleryMost=1); put(x, [a, b, c], code=400); assert page(x)["gallery"] == [a] and put(x, [b, a])["gallery"]["items"] == [b, a]      # a smaller number takes nothing away from the store
    numbers(); assert seller(x, x.sid)["pictures"] == [b, a]
    for bad in ("3", "0", "one", "1 x"): desk(x, x.sid, "pictures_out", 422, which=bad)
    desk(x, x.sid, "pictures_out", which="1"); assert page(x)["gallery"] == [a]; desk(x, x.sid, "pictures_out", which="all"); assert "gallery" not in page(x)

def test_an_area_set_by_staff(on):
    x = on("shopStoreArea"); assert reach(x) == Z.TOO_FAR and place(x)["area"] is None
    for bad in ({"km": 0}, {"km": 101}, {"km": 5, "pins": "12"}): desk(x, x.sid, "area", 422, **bad)
    desk(x, x.sid, "area", km=9, pins="560032, 560033"); assert reach(x) is None and place(x)["area"] == {"km": 9, "pins": ["560032", "560033"]}
    ok(x.c.patch(f"/shop/stores/{x.sid}", headers=x.seller, json={"quickKm": 2, "settings": {"quickPins": []}})); assert reach(x) is None      # the store can't change it
    desk(x, x.sid, "area", km=2); assert reach(x) == Z.TOO_FAR; desk(x, x.sid, "area", km=9); numbers(quickMostKm=4); assert reach(x) == Z.TOO_FAR; numbers()      # the widest area of the admin stays the limit
    desk(x, x.sid, "area_out"); assert place(x)["area"] is None and reach(x) == Z.TOO_FAR

def test_stars_and_bookings(on):
    x = on("shopStoreStars", "shopHomeBookings", "shopReviews", "shopBookings"); assert "stars" not in page(x) and today(x)["bookings"] == {"asked": 0, "today": 0, "next": None}
    now = M.now_ms(); soon, later = now + 3 * B.DAY, now + 4 * B.DAY
    with SessionLocal() as db:
        i = db.get(S.ShopItem, x.rice); i.stars_sum, i.stars_n = 9, 2
        for n, (state, at) in enumerate((("asked", soon), ("yes", later), ("yes", soon + 5), ("no", soon), ("yes", now - 2 * B.DAY), ("asked", now - 2 * B.DAY))): db.add(S.ShopBooking(store_id=x.sid, user_id=None, what="Table", people=4, from_at=at, state=state, key=f"place-{n}-{now}"))
        db.commit()
    assert page(x)["stars"] == today(x)["stars"] == {"stars": 4.5, "count": 2}; b = today(x)["bookings"]; assert (b["asked"], b["today"]) == (1, 0) and (b["next"]["at"], b["next"]["people"]) == (soon + 5, 4)
    with SessionLocal() as db: db.query(S.ShopBooking).filter(S.ShopBooking.store_id == x.sid).delete(); db.commit()
