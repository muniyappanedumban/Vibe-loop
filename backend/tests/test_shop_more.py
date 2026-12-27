"""Modules 39 and 40: choices and hours of a dish, a special edition with its first day, and a store of our own."""
import pytest
from sqlalchemy import select
from app import models as M, models_shop as S, shop_base as B, shop_more as MR, shop_orders as OR
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_lift import ok      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401
from tests.test_shop_orders import buy, put, shop      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture
def x(shop, monkeypatch):      # noqa: F811
    for k in MR.PARTS: monkeypatch.setitem(BASE["features"], k, True)
    yield shop
    with SessionLocal() as db:
        for r in db.scalars(select(M.KV).where(M.KV.ns == MR.NS)): db.delete(r)
        if r := db.get(M.KV, MR.OWN): db.delete(r)
        db.commit()

def sid(x):
    with SessionLocal() as db: return db.get(S.ShopItem, x.dal).store_id
def more(x, **b): return x.c.put(f"/shop/stores/{sid(x)}/products/{x.dal}/more", headers=x.seller, json=b)
def item(x): return ok(x.c.get(f"/shop/products/{x.dal}", headers=x.buyer))
def add(x, qty=1, **b): return x.c.put("/shop/cart/lines", headers=x.buyer, json={"productId": x.dal, "qty": qty, **b})

def test_choices_go_into_the_price_the_order_and_the_kitchen(x):
    base = item(x)["price"]; r = ok(more(x, choices=[{"name": "Less spicy"}, {"name": "Extra cheese", "price": 2000}])); a, c = [i["id"] for i in r["choices"]]
    with SessionLocal() as db: db.get(S.ShopItem, x.dal).state = "live"; db.get(M.Product, x.dal).active = True; db.commit()      # new words are looked at first
    assert [i["name"] for i in item(x)["choices"]] == ["Less spicy", "Extra cheese"]
    assert add(x, picks=["nothing"]).status_code == 409
    ln = ok(add(x, 2, picks=[a, c]))["parts"][0]["lines"][0]; assert ln["price"] == base + 2000 and ln["name"].endswith("(Less spicy, Extra cheese)")
    assert ok(add(x, 1))["parts"][0]["lines"][0]["price"] == base + 2000      # another number keeps the choices
    o = buy(x)
    with SessionLocal() as db:
        n = db.scalar(select(S.ShopOrderLine).where(S.ShopOrderLine.part_id == o["parts"][0]["id"])); q = db.get(S.ShopOrderPart, n.part_id).quote["items"][0]
        assert n.name.endswith("(Less spicy, Extra cheese)") and n.price == base + 2000 == q["price"] and q["name"] == n.name
        assert not [k for k in db.scalar(select(S.ShopCart).where(S.ShopCart.user_id == db.get(S.ShopOrder, o["id"]).buyer_id)).ways if k.startswith("+")]
    ok(add(x, 1, picks=[c])); ok(more(x, choices=[])); ln = ok(x.c.get("/shop/cart", headers=x.buyer))["parts"][0]["lines"][0]; assert "Choose again" in ln["problem"]; ok(add(x, 0))

def test_hours_first_day_and_groups(x):
    from datetime import datetime, timedelta
    n = datetime.now(B.IST); h = lambda d: (n + timedelta(hours=d)).strftime("%H:%M")      # noqa: E731
    ok(more(x, hours={"from": h(2), "to": h(3)})); assert item(x)["wait"].startswith("Made from") and add(x).status_code == 409
    ok(more(x, hours={"from": h(-1), "to": h(1)})); assert item(x)["wait"] is None
    day = M.now_ms() + 2 * B.DAY; ok(more(x, **{"from": day, "pieces": 200})); i = item(x); assert i["wait"].startswith("On sale") and i["pieces"] == 200 and i["starts"] == day and add(x).status_code == 409
    with SessionLocal() as db: assert x.dal in MR.not_yet(db, M.now_ms())
    assert more(x, only=["list:look"]).status_code == 403
    with SessionLocal() as db: MR.set_own(db, sid(x), True); db.commit()
    assert more(x, only=["nothere:*"]).status_code == 422 == more(x, only=["creator" + ":*"]).status_code; ok(more(x, only=["list:look"])); assert item(x)["wait"] == "Only for some of our members" and item(x)["store"]["ours"]

def test_our_own_store_pays_itself_nothing(x):
    from app.shop_pay import _ours, may_sell
    at = f"/admin/shop/desks/sellers/{sid(x)}"; assert any(a["key"] == "own" for a in ok(x.c.get(at, headers=x.admin))["actions"])
    ok(x.c.post(at, headers=x.admin, json={"action": "own", "reason": "for a test"})); ok(put(x, x.dal, 1)); o = buy(x)
    with SessionLocal() as db:
        s = db.get(S.ShopStore, sid(x)); assert may_sell(db, s) is None and B.gst_no(db, s) == _ours(db)["gstin"] and db.get(S.ShopOrderPart, o["parts"][0]["id"]).quote["saleFee"] is None
    ok(x.c.post(at, headers=x.admin, json={"action": "notown", "reason": "for a test"}))
    with SessionLocal() as db: assert not MR.own(db)

def test_off_means_not_there(shop):      # noqa: F811
    x = shop; r = ok(x.c.get(f"/shop/stores/{sid(x)}/products/{x.dal}/more", headers=x.seller)); assert not r["menu"] and not r["editions"] and item(x)["choices"] == []
    assert more(x, choices=[{"name": "Less spicy"}]).status_code == 404 and more(x, pieces=5).status_code == 404
    assert x.c.get(f"/shop/stores/{sid(x)}/products/{x.dal}/more", headers=x.buyer).status_code in (403, 404)

def test_cake_words_go_to_the_order_and_leave_the_cart(x):      # vl6 19 Dec: café and bakery
    from tests.test_shop_orders import x_add
    with SessionLocal() as db: db.get(S.ShopItem, x.dal).state = "live"; db.get(M.Product, x.dal).active = True; db.commit()
    assert item(x)["cakeWishes"] is False and add(x, 1, cake={"write": "Hi"}).status_code == 409      # 27 Dec (LoopVib15's copy): dal is no cake, so no cake fields and no cake wish for it
    cake = x_add(x, "Chocolate cake", 45000); x.dal = cake      # the cake fields come with a cake: by its name, or by a kind called cakes or bakery
    assert item(x)["cakeWishes"] is True
    ln = ok(add(x, 1, cake={"write": "Happy birthday Asha", "eggless": True}))["parts"][0]["lines"][0]
    assert ln["name"].endswith("(eggless, on the cake: Happy birthday Asha)")
    o = buy(x)
    with SessionLocal() as db:
        n = db.scalar(select(S.ShopOrderLine).where(S.ShopOrderLine.part_id == o["parts"][0]["id"])); assert "on the cake: Happy birthday Asha" in n.name
        assert not [k for k in db.scalar(select(S.ShopCart).where(S.ShopCart.user_id == db.get(S.ShopOrder, o["id"]).buyer_id)).ways if k.startswith("~")]

def test_cake_wishes_off_by_default(x, monkeypatch):
    monkeypatch.setitem(BASE["features"], "shopCake", False)
    with SessionLocal() as db: db.get(S.ShopItem, x.dal).state = "live"; db.get(M.Product, x.dal).active = True; db.commit()
    from tests.test_shop_orders import x_add
    x.dal = x_add(x, "Birthday cake", 50000); assert item(x)["cakeWishes"] is False      # a cake, but the store doesn't take wishes
    assert add(x, 1, cake={"write": "Hi"}).status_code == 403 and MR.cake_words({"write": "x" * 99}) == "on the cake: " + "x" * 99

def test_flash_sale_price_countdown_and_last_piece(x):      # vl6 19 Dec
    from app import shop_flash as F
    for k in F.PARTS: BASE["features"][k] = True
    try:
        with SessionLocal() as db: db.get(S.ShopItem, x.dal).state = "live"; db.get(M.Product, x.dal).active = True; usual = db.get(M.Product, x.dal).price; db.commit()
        url = f"/shop/stores/{sid(x)}/products/{x.dal}/flash"; now = M.now_ms()
        assert x.c.put(url, headers=x.seller, json={"price": usual + 100, "until": now + 60_000, "pieces": 1}).status_code == 422
        assert x.c.put(url, headers=x.seller, json={"price": usual - 100, "until": now + 9 * 86_400_000, "pieces": 1}).status_code == 422
        ok(x.c.put(url, headers=x.seller, json={"price": usual - 100, "until": now + 60_000, "pieces": 1}))
        p = item(x); assert p["flash"]["left"] == 1 and p["flash"]["until"] == now + 60_000 and p["price"] < usual
        ok(add(x, 1)); buy(x)
        assert item(x)["flash"] is None      # the last piece ended it
        ok(x.c.put(url, headers=x.seller, json={})); assert ok(x.c.get(url, headers=x.seller))["sale"] == {}
    finally:
        for k in F.PARTS: BASE["features"][k] = False
        with SessionLocal() as db: r = db.get(M.KV, (F.NS, x.dal)); db.delete(r) if r else None; db.commit()

def test_store_stars_for_buyers(x, monkeypatch):      # vl6 19 Dec: seller ratings
    monkeypatch.setitem(BASE["features"], "shopReviews", True)
    with SessionLocal() as db: i = db.get(S.ShopItem, x.dal); i.state = "live"; i.stars_sum, i.stars_n = 9, 2; db.get(M.Product, x.dal).active = True; db.commit()
    assert item(x)["store"]["stars"] == {"stars": 4.5, "count": 2}
    monkeypatch.setitem(BASE["features"], "shopReviews", False); assert item(x)["store"]["stars"] is None


def test_menu_sections_and_food_mark(x):
    assert more(x, section="  Main   course ", veg="veg").status_code == 200
    it = item(x); assert it["section"] == "Main course" and it["veg"] == "veg"
    assert more(x, veg="meat").status_code == 422
