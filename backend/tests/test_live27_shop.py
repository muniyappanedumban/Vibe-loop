"""Live engines of the shop and the food (live27/shop.py): the three small server fields are there only while their own switch is on, and each points at the part it belongs to."""
import pytest
from app import models as M, models_shop as S, my_day as MD
from app.config_resolver import BASE
from app.db import SessionLocal
from app.live27 import shop as L
from tests.test_lift import ok      # noqa: F401
from tests.test_my_day import RECIPE, cfg      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401
from tests.test_shop_more import more, x      # noqa: F401
from tests.test_shop_orders import buy, put, shop      # noqa: F401
dated = pytest.mark.usefixtures("dated")


def cards(x): return {i["id"]: i for i in ok(x.c.get("/shop/search", headers=x.buyer))["items"]}

@dated
def test_the_hours_of_a_dish_reach_the_clock_only_with_its_switch(x, monkeypatch):      # noqa: F811
    ok(more(x, hours={"from": "07:00", "to": "11:30"})); assert "madeAt" not in cards(x)[x.dal]
    monkeypatch.setitem(BASE["features"], "hourMenu", True); c = cards(x); assert c[x.dal]["madeAt"] == {"from": "07:00", "to": "11:30"} and all("madeAt" not in v for k, v in c.items() if k != x.dal)
    monkeypatch.setitem(BASE["features"], "shopMenu", False); assert "madeAt" not in cards(x)[x.dal]

@dated
def test_only_a_store_that_cooks_gets_the_minutes_since_the_kitchen(shop, monkeypatch):      # noqa: F811
    ok(put(shop, shop.rice, 1)); o = buy(shop); see = lambda: ok(shop.c.get(f"/shop/orders/{o['id']}", headers=shop.buyer))["parts"][0]["store"]      # noqa: E731
    def kind(k):
        with SessionLocal() as db: s = db.get(S.ShopStore, shop.sid); was = s.kind; s.kind = k; db.commit(); return was
    was = kind("kitchen")
    try:
        assert "food" not in see(); monkeypatch.setitem(BASE["features"], "warmClock", True); assert see()["food"] is True
        kind("grocery"); assert "food" not in see()
    finally: kind(was)

def test_the_list_of_recipes_names_what_goes_in_only_for_the_fridge(client, dated, riya, cfg):      # noqa: F811
    cfg(myDay=True, myDayRecipes=True)
    with SessionLocal() as db: db.merge(M.KV(ns=MD.RECIPE, key="lf-pongal", value={**RECIPE, "slug": "lf-pongal", "published": True, "checkedBy": {"name": "A. Checker"}})); db.merge(M.KV(ns=MD.RECIPE, key="lf-hidden", value={**RECIPE, "slug": "lf-hidden", "published": True})); db.commit()
    try:
        get = lambda: {i["slug"]: i for i in ok(client.get("/myday/recipes", headers=riya))["items"]}      # noqa: E731
        a = get(); assert "has" not in a["lf-pongal"] and "lf-hidden" not in a
        cfg(fridgeLight=True); b = get(); assert b["lf-pongal"]["has"] == [i["name"] for i in RECIPE["ingredients"]] and "lf-hidden" not in b and "ingredients" not in b["lf-pongal"]
    finally:
        with SessionLocal() as db:
            for k in ("lf-pongal", "lf-hidden"): db.delete(db.get(M.KV, (MD.RECIPE, k)))
            db.commit()

def test_what_belongs_to_a_chat_or_a_store_page_has_no_page_of_its_own():
    assert set(L.IN_PLACE) == {"groupStreet", "dishTable"} and not set(L.IN_PLACE) & set(L.WORDS); assert len(L.ENGINES) == 17

def test_cooked_meals_are_a_kind_of_their_own_beside_home_food():
    """Lift the lid asks for both (DISH_KINDS in shopReal.ts), and leaves out batter and pickles."""
    from app.shop_kinds_start import KINDS, STORES
    assert {"meals", "food", "food.batter", "food.pickles"} <= set(KINDS) and "food.meals" not in KINDS; assert set(next(s["kinds"] for s in STORES if s["id"] == "kitchen")) == {"meals", "food"}
