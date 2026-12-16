"""LoopVib Passport (loopPassport, OFF): counted from finished things only, seen only by those the person chose, and a shared copy without money or trips."""
import io
import pytest
from app import loop_passport as P, models as M, models_lift as L
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_drivers import go, people      # noqa: F401
from tests.test_shop_order_times import both, mine, packed, part      # noqa: F401
from tests.test_shop_orders import ok, shop      # noqa: F401

def test_levels_hold_also_when_typed_wrong(monkeypatch):
    monkeypatch.setattr(P, "rule", lambda db, k, s=None: {"passMeSilver": 25, "passMeGold": 10, "passMePlatinum": 100}[k])
    f = lambda n: P.level(None, "Me", n)      # noqa: E731
    assert [f(n)["name"] for n in (0, 9, 10, 25, 99, 100)] == ["Bronze", "Bronze", "Silver", "Gold", "Gold", "Platinum"] and f(17) == {"name": "Silver", "next": "Gold", "left": 8, "percent": 46} and f(500)["next"] is None

@pytest.mark.parametrize("design", P.LOOK)
def test_every_design_can_be_drawn(design):
    from PIL import Image
    d = {"page": "rides", "title": "Ride and Parcel Passport", "note": P.NOTE, "name": "ரியா Sharma with a very long name that needs two lines", "sub": "@riya", "since": M.now_ms(), "link": "https://example.org/@riya", "level": {"name": "Gold", "next": "Platinum", "left": 1200, "percent": 40},
         "facts": [P._fact(str(i), "Kilometres", 1234) for i in range(7)] + [P._fact("spent", "Spent", 123456, True)], "stamps": [{"key": str(i), "name": "Shared the way with somebody", "at": M.now_ms()} for i in range(5)], "trips": [{"from": "Salem", "to": "Erode", "km": 62, "at": M.now_ms(), "parcel": False}]}
    for look in P.LOOK[design]: im = Image.open(io.BytesIO(P.draw(d, design, look))); assert im.width == 1080 and 900 < im.height < 4200

def test_who_sees_what(both, monkeypatch):      # noqa: F811
    x = both; c = x.c; off = lambda h: c.get("/me/loop-passport", headers=h).status_code; assert off(x.buyer) == 404      # noqa: E731
    monkeypatch.setitem(BASE["features"], "loopPassport", True); o, num, p, j = packed(x); me = ok(c.get("/me", headers=x.buyer))["id"]; get = lambda **q: ok(c.get("/me/loop-passport", headers=x.buyer, params=q)); n = lambda d, k: next((f["value"] for f in d["facts"] if f["key"] == k), None)      # noqa: E731
    before = n(get(), "orders"); t = ok(c.post(f"/shop-jobs/{j}/take", headers=x.d)); go(c, x.d, j, "picked", code=part(x, p)["handCode"]); go(c, x.d, j, "at_door"); assert n(get(), "orders") == before      # not before it is there
    go(c, x.d, j, "delivered", code=mine(x, o)["doorCode"], cashPaise=t["cashPaise"]); d = get(); assert n(d, "orders") == before + 1 and n(d, "spent") > 0 and d["who"] == {"profile": "me", "store": "me", "rides": "me"} and any(s["key"] == "order1" for s in d["stamps"])
    other = lambda page="profile": c.get(f"/users/{me}/loop-passport?page={page}", headers=x.seller); assert other().status_code == 404
    ok(c.put("/me/loop-passport", headers=x.buyer, json={"who": {"profile": "everyone"}, "design": "bold"})); v = ok(other()); assert v["design"] == "bold" and n(v, "spent") is None and other("rides").status_code == 404
    s = ok(c.get(f"/me/loop-passport?page=store&storeId={x.sid}", headers=x.seller)); assert s["storeId"] == x.sid and n(s, "delivered") >= 1 and c.get(f"/me/loop-passport?page=store&storeId={x.sid}", headers=x.buyer).status_code == 404
    for f, head in (("png", b"\x89PNG"), ("pdf", b"%PDF"), ("xlsx", b"PK")): r = c.get(f"/me/loop-passport/file?format={f}&look=glass", headers=x.buyer); assert r.status_code == 200 and r.content.startswith(head) and r.headers["cache-control"] == "private, no-store"
    assert c.put("/me/loop-passport", headers=x.buyer, json={"design": "gold"}).status_code == 422

def test_trips_are_shown_only_when_wanted(both, monkeypatch):      # noqa: F811
    x = both; monkeypatch.setitem(BASE["features"], "loopPassport", True); me = ok(x.c.get("/me", headers=x.buyer))["id"]; now = M.now_ms()
    with SessionLocal() as db: db.add(L.LiftOrder(number=f"LFP{now}"[:20], person_id=me, key=str(now), service="bike", state="done", from_name="Salem", to_name="Erode", km=62, begin_at=now, end_at=now)); db.commit()
    ok(x.c.put("/me/loop-passport", headers=x.buyer, json={"who": {"rides": "everyone"}, "trips": False})); see = lambda: ok(x.c.get(f"/users/{me}/loop-passport?page=rides", headers=x.seller))      # noqa: E731
    assert ok(x.c.get("/me/loop-passport?page=rides", headers=x.buyer))["trips"][0]["to"] == "Erode" and see()["trips"] == []; ok(x.c.put("/me/loop-passport", headers=x.buyer, json={"trips": True})); assert see()["trips"][0]["from"] == "Salem"
