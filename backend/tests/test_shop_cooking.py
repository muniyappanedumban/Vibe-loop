"""What will you cook (shopCookFor, OFF): packs for so many people, which product fits a word, the stores near, and the cart after the buyer's yes."""
import pytest
from app import models as M, models_shop as S, my_day as MD, shop_cooking as CK
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from tests.test_shop_orders import ok, shop, x_add  # noqa: F401
from tests.test_my_day import RECIPE

def test_amounts():
    assert CK.packs(CK.base(1.5, "kg"), CK.size("500 g")) == 3 and CK.packs(CK.base(250, "g"), CK.size("", "Toor dal 1 kg")) == 1 and CK.packs(CK.base(1.2, "litre"), CK.size("6 x 200 ml")) == 1
    assert CK.packs(CK.base(1, "cup"), CK.size("1 kg")) is None and CK.packs(CK.base(4, ""), CK.size("1 kg")) is None and CK.packs(CK.base(7, ""), CK.size("6 pcs")) == 2 and CK.base(None, "kg") is None
    assert CK.packs(CK.base(0.3, "kg"), CK.size("100 g")) == 3      # no fourth pack from a rounding rest

def test_which_product_fits():
    assert CK.fits("Onion", "Fresh Onions 1 kg") == CK.fits("Onion", "Pyaz") == CK.fits("Tomatoes", "Tomato") == 1 and CK.fits("Rice", "Liquorice sticks") == 0
    assert CK.fits("Moong dal", "Toor dal") == 0.5 and CK.fits("Moong dal", "Moong Dal 500 g") == 1 and CK.fits("Coriander leaves", "Curry leaves") == 0 and CK.fits("Maida flour", "Atta flour") == 0

@pytest.fixture
def cook(shop, monkeypatch):
    for p in ("shopCookFor", "myDay", "myDayRecipes"): monkeypatch.setitem(BASE["features"], p, True)
    r = {**RECIPE, "slug": "dal-rice", "title": "Dal rice", "servings": 2, "published": True, "checkedBy": {"name": "A. Checker", "role": "cook"},
         "ingredients": [{"name": "Rice", "qty": 300, "unit": "g"}, {"name": "Moong dal", "qty": 0.5, "unit": "cup"}, {"name": "Water", "qty": 1, "unit": "litre"}, {"name": "Saffron", "qty": 1, "unit": "g"}]}
    with SessionLocal() as db:
        kv_put(db, MD.RECIPE, "dal-rice", r); kv_put(db, MD.RECIPE, "secret", {**r, "slug": "secret", "checkedBy": None}); db.get(S.ShopItem, shop.rice).unit = "1 kg"; db.commit()
    return shop
def look(x, more="", h=None): return ok(x.c.get(f"/shop/cook/dal-rice?people=8{more}", headers=h or x.buyer))
def lines(s): return {l["part"]: l for l in s["lines"]}

def test_off_and_unchecked(cook, monkeypatch):
    x = cook; assert [i["slug"] for i in ok(x.c.get("/shop/cook", headers=x.buyer))["items"]] == ["dal-rice"] and x.c.get("/shop/cook/secret", headers=x.buyer).status_code == 404 and x.c.get("/shop/cook/dal-rice?people=51", headers=x.buyer).status_code == 422
    for k in ("shopCookFor", "myDayRecipes"):
        monkeypatch.setitem(BASE["features"], k, False)
        for r in (x.c.get("/shop/cook", headers=x.buyer), x.c.get("/shop/cook/dal-rice", headers=x.buyer), x.c.post("/shop/cook/dal-rice/cart", headers=x.buyer, json={"storeId": x.sid, "lines": [{"productId": x.rice, "qty": 1}]})): assert r.status_code == 404, k
        monkeypatch.setitem(BASE["features"], k, True)

def test_so_many_people(cook):
    x = cook; j = look(x); assert j["parts"][0]["qty"] == 1200 and j["parts"][2]["home"] and not j["parts"][0]["home"] and j["address"]
    s = j["stores"][0]; assert s["id"] == x.sid and s["found"] == 1 and s["of"] == 3; l = lines(s)
    assert l[0]["productId"] == x.rice and l[0]["qty"] == 2 and l[0]["sized"] and l[0]["exact"] and l[0]["price"] == 5000
    assert l[1]["productId"] == x.dal and not l[1]["exact"] and not l[1]["sized"] and l[1]["qty"] == 1 and set(l) == {0, 1}      # plain "Dal" is shown, never as moong dal
    moong = x_add(x, "Moong Dal 500 g", 6000); assert lines(look(x)["stores"][0])[1]["productId"] == moong
    assert look(x, h=x.seller)["stores"] == []      # not from the own store

def test_what_is_sold_out_or_not_veg_is_left_out(cook):
    x = cook
    with SessionLocal() as db: db.get(S.ShopItem, x.rice).diet = "nonveg"; db.commit()
    assert 0 not in lines(look(x)["stores"][0])
    with SessionLocal() as db: db.get(S.ShopItem, x.rice).diet = None; db.get(S.ShopItem, x.dal).state = "off"; db.commit()
    assert set(lines(look(x)["stores"][0])) == {0}

def test_far_stores_and_no_address(cook):
    x = cook
    with SessionLocal() as db: db.get(S.ShopStore, x.sid).lat = 20.0; db.commit()
    assert look(x)["stores"] == [] and look(x, f"&storeId={x.sid}")["stores"][0]["id"] == x.sid
    with SessionLocal() as db:
        for a in db.query(S.ShopAddress).all(): a.lat = a.lng = None
        db.commit()
    j = look(x); assert j["stores"] == [] and j["address"] is False

def test_into_the_cart_once_and_all_or_nothing(cook):
    x = cook; go = lambda ls, code=200: ok(x.c.post("/shop/cook/dal-rice/cart", headers=x.buyer, json={"storeId": x.sid, "lines": ls}), code); L = [{"productId": x.rice, "qty": 2}, {"productId": x.dal, "variantId": None, "qty": 1}]  # noqa: E731
    def cart():
        with SessionLocal() as db: return {l.product_id: l.qty for l in db.query(S.ShopCartLine).all()}
    go([L[0], {"productId": "prd_nobody", "qty": 1}], 404); assert cart() == {}
    go(L); go(L); assert cart() == {x.rice: 2, x.dal: 1}
    with SessionLocal() as db: assert db.query(S.ShopOrder).count() == 0 and db.query(M.Order).filter(M.Order.kind == "shop").count() == 0

def test_a_list_never_buys_five_hundred_packs(shop, monkeypatch):
    x = shop; monkeypatch.setitem(BASE["features"], "shopListMatch", True)
    r = ok(x.c.post(f"/shop/stores/{x.sid}/match", headers=x.buyer, json={"lines": ["500 g rice", "2 dal", "3 kg rice"]}))["items"]; assert [i["qty"] for i in r] == [1, 2, 3]
