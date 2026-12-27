"""The two shop engines of 26 Dec: the waiting room in front of a flash sale, and the stock forecast of a store (both OFF)."""
import time
import pytest
from app import fair_queue as Q, models as M, models_shop as S, shop_base as B
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_lift import ok      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401
from tests.test_shop_orders import buy, put, shop      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture
def x(shop, monkeypatch):      # noqa: F811
    for k in ("shopFlash", "fairQueue", "stockForecast", "spinView"): monkeypatch.setitem(BASE["features"], k, True)
    yield shop
    with SessionLocal() as db:
        from sqlalchemy import delete
        db.execute(delete(M.KV).where(M.KV.ns.in_((Q.NS, Q.IN, "shop_flash", "stockahead", "spinview")))); db.commit()

def sid(x):
    with SessionLocal() as db: return db.get(S.ShopItem, x.dal).store_id
def again(x):
    with SessionLocal() as db: r = db.get(M.KV, (Q.NS, x.dal)); r.value = {**r.value, "next": 0}; db.commit()

def test_the_sale_price_waits_for_ones_turn(x):
    at = f"/shop/stores/{sid(x)}/products/{x.dal}"; room = f"/shop/products/{x.dal}/room"; price = lambda h: ok(x.c.get(f"/shop/products/{x.dal}", headers=h))      # noqa: E731
    usual = price(x.buyer)["price"]; two = login(x.c, "u4@demo.vibeloop.app"); now = M.now_ms(); assert x.c.post(room, headers=x.buyer).status_code == 409      # no sale, no room
    ok(x.c.put(f"{at}/flash", headers=x.seller, json={"price": 5000, "from": now + 4000, "until": now + 3_600_000, "pieces": 5})); ok(x.c.put(f"{at}/room", headers=x.seller, json={"on": True, "atOnce": 1, "minutes": 5}))
    assert x.c.put(f"{at}/room", headers=x.buyer, json={"on": True}).status_code == 404
    with SessionLocal() as db:
        for i in db.scalars(__import__("sqlalchemy").select(M.User)): i.created_at = 1
        db.commit()
    a, b = ok(x.c.post(room, headers=x.buyer)), ok(x.c.post(room, headers=two)); assert (a["state"], b["state"], b["waiting"]) == ("wait", "wait", 2) and b["ahead"] is None and len(b["code"]) == 64 and b["secret"] is None      # nobody knows the order yet
    time.sleep(max(0, (now + 4100 - M.now_ms()) / 1000)); a, b = ok(x.c.get(room, headers=x.buyer)), ok(x.c.get(room, headers=two)); a = ok(x.c.get(room, headers=x.buyer)); assert sorted((a["state"], b["state"])) == ["turn", "wait"] and a["secret"]
    first, second = (x.buyer, two) if a["state"] == "turn" else (two, x.buyer); assert price(first)["flash"]["price"] == 5000 and price(second)["flash"] is None and price(second)["price"] == usual > price(first)["price"]
    with SessionLocal() as db: Q.used(db, _id(x, first), x.dal); db.commit()
    again(x); assert ok(x.c.get(room, headers=second))["state"] == "turn" and ok(x.c.get(room, headers=first))["state"] == "done" and price(first)["flash"] is None
    with SessionLocal() as db:
        for r in db.scalars(__import__("sqlalchemy").select(M.KV).where(M.KV.ns == Q.IN)): r.value = {**r.value, "until": 1}
        db.commit()
    assert ok(x.c.get(room, headers=second))["state"] == "missed"; again(x); assert ok(x.c.post(room, headers=second))["state"] in ("wait", "turn")      # to the end of the line, not out of it

def _id(x, h): return x.c.get("/me", headers=h).json()["id"]

def test_a_fresh_account_waits_a_day(x):
    now = M.now_ms(); at = f"/shop/stores/{sid(x)}/products/{x.dal}"; ok(x.c.put(f"{at}/flash", headers=x.seller, json={"price": 5000, "from": now + 60_000, "until": now + 3_600_000, "pieces": 5})); ok(x.c.put(f"{at}/room", headers=x.seller, json={"on": True}))
    with SessionLocal() as db: db.get(M.User, _id(x, x.buyer)).created_at = now; db.commit()
    assert x.c.post(f"/shop/products/{x.dal}/room", headers=x.buyer).status_code == 403

def test_a_store_sees_what_runs_out_and_why(x):
    from sqlalchemy import select
    s = x.sid; at = f"/shop/stores/{s}/ahead"; assert ok(x.c.get(at, headers=x.seller))["items"] == [] and x.c.get(at, headers=x.buyer).status_code == 404
    with SessionLocal() as db:
        t = db.scalar(select(S.ShopStock).where(S.ShopStock.product_id == x.rice)); t.on_hand, t.held = 30, 0; db.get(S.ShopStore, s).hours = {}
        for d in range(1, 29): db.add(S.ShopStockMove(stock_id=t.id, key=f"test:{d}", kind="sold", qty=-6, at=M.now_ms() - d * B.DAY))
        db.commit()
    i = ok(x.c.get(at, headers=x.seller))["items"][0]; assert i["productId"] == x.rice and i["days"] == 4 and i["left"] == 30 and i["add"] == 84 and i["why"] == [{"k": "usual", "n": 6}]


def test_a_product_turns_after_staff_have_looked(x, monkeypatch):
    from app import near_base as NB
    from app.cache import cache
    from tests.test_v6 import upload_png
    told = []; monkeypatch.setattr(NB, "tell", lambda uid, title, body, route, params=None: told.append((uid, title, route))); at = f"/shop/stores/{sid(x)}/products/{x.dal}/spin"; see = lambda: ok(x.c.get(f"/shop/products/{x.dal}/spin", headers=x.buyer))["pictures"]      # noqa: E731
    l = [upload_png(x.c, x.seller) for _ in range(9)]; go = lambda p, h=None: x.c.put(at, headers=h or x.seller, json={"pictures": p}); assert ok(x.c.get(at, headers=x.seller))["state"] == "none" and see() == []      # noqa: E731
    assert go(l[:7]).status_code == 422 and go(l[:7] + l[:1]).status_code == 400 and go(l[:8], x.buyer).status_code in (403, 404)
    assert ok(go(l[:8]))["state"] == "wait" and see() == []; say = lambda **b: x.c.post(f"/admin/spins/{x.dal}", headers=x.admin, json=b)      # noqa: E731
    q = ok(x.c.get("/admin/spins", headers=x.admin))["items"]; assert [i["id"] for i in q] == [x.dal] and q[0]["n"] == 8 and q[0]["product"] == "Dal"; assert ok(x.c.get("/admin/spins?q=rice", headers=x.admin))["items"] == []
    assert say(ok=False).status_code == 400; ok(say(ok=True)); assert len(see()) == 8 and told[-1][2] == "SpinMake"; assert ok(go(l[:8]))["state"] == "open"      # the same photos again: the yes stays
    assert ok(go(l[1:9]))["state"] == "wait" and see() == []; ok(say(ok=False, note="A phone number is on it")); assert ok(x.c.get(at, headers=x.seller))["note"] == "A phone number is on it"; assert ok(go(l[1:9]))["state"] == "off"
    from app import user_app as UA
    real = UA.setting; monkeypatch.setattr(UA, "setting", lambda db, p, u=None, *a: False if p == "defaults.engines.spinReview" else "business" if p == "defaults.engines.spinSellers" and u is False else real(db, p, u, *a)); assert ok(go(l[:8]))["state"] == "wait"      # after a no somebody looks, also without the review
    ok(x.c.delete(at, headers=x.seller)); assert ok(go(l[:8]))["state"] == "open" and len(see()) == 8; monkeypatch.setitem(BASE["features"], "spinView", False); cache.clear(); assert x.c.get(f"/shop/products/{x.dal}/spin", headers=x.buyer).json() == {"pictures": []}; ok(x.c.delete(at, headers=x.seller))

def test_a_room_that_is_closed_says_why(x):
    """The curtain tells sold out, ended and not planned apart."""
    at = f"/shop/stores/{sid(x)}/products/{x.dal}"; look = lambda: ok(x.c.get(f"/shop/products/{x.dal}/room", headers=x.buyer)); now = M.now_ms(); r = look(); assert (r["open"], r["why"]) == (False, "none") and abs(r["now"] - now) < 60_000      # noqa: E731
    ok(x.c.put(f"{at}/flash", headers=x.seller, json={"price": 5000, "from": now + 60_000, "until": now + 3_600_000, "pieces": 2})); assert look()["why"] == "none"; ok(x.c.put(f"{at}/room", headers=x.seller, json={"on": True})); assert look()["open"] is True
    def sale(**k):
        with SessionLocal() as db: r = db.get(M.KV, ("shop_flash", x.dal)); r.value = {**r.value, **k}; db.commit()
    sale(sold=2); assert look()["why"] == "sold"; sale(sold=1, until=now - 1, **{"from": now - 5000}); assert look()["why"] == "ended"
    ok(x.c.put(f"{at}/flash", headers=x.seller, json={})); assert look()["why"] == "none"

def test_who_puts_the_line_away_pays_the_usual_price(x, monkeypatch):
    """27 Dec: with the waiting room off for oneself, the sale price came without a turn."""
    from app import feature_center as F
    monkeypatch.setitem(BASE["features"], "extensions", True); assert not F.may_switch_off("shopHandCode", {"userOff": True})
    now = M.now_ms(); at = f"/shop/stores/{sid(x)}/products/{x.dal}"; price = lambda: ok(x.c.get(f"/shop/products/{x.dal}", headers=x.buyer))      # noqa: E731
    ok(x.c.put(f"{at}/flash", headers=x.seller, json={"price": 5000, "from": now + 1000, "until": now + 3_600_000, "pieces": 5})); ok(x.c.put(f"{at}/room", headers=x.seller, json={"on": True, "atOnce": 1, "minutes": 5})); time.sleep(1.2)
    assert price()["flash"] is None; ok(x.c.put("/me/extensions/fairQueue", headers=x.buyer, json={"on": False}))
    try: assert price()["flash"] is None
    finally: ok(x.c.put("/me/extensions/fairQueue", headers=x.buyer, json={"on": True})); ok(x.c.put(f"{at}/room", headers=x.seller, json={"on": False}))
    assert price()["flash"]
