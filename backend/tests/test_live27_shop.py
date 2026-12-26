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
    assert set(L.IN_PLACE) == {"groupStreet", "dishTable", "playableAd"} and not set(L.IN_PLACE) & set(L.WORDS); assert len(L.ENGINES) == 23

def test_cooked_meals_are_a_kind_of_their_own_beside_home_food():
    """Lift the lid asks for both (DISH_KINDS in shopReal.ts), and leaves out batter and pickles."""
    from app.shop_kinds_start import KINDS, STORES
    assert {"meals", "food", "food.batter", "food.pickles"} <= set(KINDS) and "food.meals" not in KINDS; assert set(next(s["kinds"] for s in STORES if s["id"] == "kitchen")) == {"meals", "food"}

def test_a_jewel_is_asked_for_its_stone_and_metal():
    from app.shop_kinds_start import KINDS, STORES
    ask = {q["name"]: q for q in KINDS["jewellery"][2]}; assert {"Stone", "Stone size", "Metal"} <= set(ask) and {"Diamond", "Ruby", "Emerald", "Sapphire"} <= set(ask["Stone"]["options"]) and not any(q.get("must") for q in ask.values())
    assert all(k in KINDS for s in STORES for k in s["kinds"])

@dated
def test_the_game_of_an_ad_goes_through_the_review_and_only_to_known_adults(client, admin, riya, cfg, monkeypatch):      # noqa: F811
    from app.providers import razorpay
    from app import ads_auction as AU, playable_ad as PA
    from app.routes_ad_creatives import AdCreative
    from tests.conftest import login
    from tests.test_ad_creatives import setup, go_live, upload
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})
    _, cp = setup(client, admin, riya); go_live(client, admin, riya, cp); v = login(client, "u5@demo.vibeloop.app"); new = f"/business/campaigns/{cp['id']}/creatives"
    base = {"title": "Lime soda", "body": "Cold lime soda for a hot day in town.", "cta": "Order now", "url": "https://soda.example.in"}
    cr = ok(client.post(new, headers=riya, json={**base, "format": "image", "media": [{"mediaId": upload(client, riya)}]})); text = ok(client.post(new, headers=riya, json={**base, "format": "text", "style": "classic", "media": []})); p = f"/business/creatives/{cr['id']}"
    put = lambda g, who=riya, at=p: client.put(at + "/game", json={"game": g}, headers=who)      # noqa: E731
    slot = lambda: client.get("/ads/slot?place=feed", headers=v).json().get("ad") or {}      # noqa: E731
    queue = lambda: next((x for x in ok(client.get("/admin/ad-review/creatives", headers=admin))["creatives"] if x["id"] == cr["id"]), {})      # noqa: E731
    say = lambda a, note="": ok(client.post(f"/admin/ads/creatives/{cr['id']}/review", json={"action": a, "note": note, "version": queue()["version"]}, headers=admin))      # noqa: E731
    send = lambda: ok(client.post(p + "/submit", headers=riya))      # noqa: E731
    send(); say("approve"); assert put("cold").status_code == 404 and client.get(p + "/game", headers=riya).status_code == 404      # switched off
    cfg(adsFestival=True, playableAd=True)
    assert ok(client.get(p + "/game", headers=riya)) == {"game": None, "status": "approved", "fits": True} and "game" not in slot()
    assert put("prize").status_code == 422 and put("cold", v).status_code in (403, 404) and put("cold", at=f"/business/creatives/{text['id']}").status_code == 400
    assert ok(put("cold")) == {"game": "cold", "status": "draft", "fits": True} and slot().get("title") != "Lime soda"      # back to staff: the ad itself rests too
    send(); assert put("wipe").status_code == 409; row = next(x for x in ok(client.get("/admin/ads/creatives", headers=admin))["creatives"] if x["id"] == cr["id"]); assert row["game"] == "cold"
    say("reject", "Not this one"); send(); say("approve"); a = slot(); assert a["title"] == "Lime soda" and a["game"] == "cold" and a["label"] == "Sponsored"
    with SessionLocal() as db:
        c = db.get(AdCreative, cr["id"]); u = db.get(M.User, "u5") or db.query(M.User).filter(M.User.email == "u5@demo.vibeloop.app").one(); assert PA.for_ad(db, u, c) == "cold" and PA.for_ad(db, u, None) is None
        with monkeypatch.context() as m: m.setattr(AU, "known_adult", lambda _u: False); assert PA.for_ad(db, u, c) is None
    cfg(playableAd=False); assert "game" not in slot(); cfg(playableAd=True, adsFestival=False); assert "game" not in slot(); cfg(adsFestival=True); assert slot()["game"] == "cold"
    assert ok(put(None)) == {"game": None, "status": "approved", "fits": True} and "game" not in slot()      # less than staff said yes to needs no new look
    assert ok(put("wipe"))["status"] == "draft"; ok(client.delete(p, headers=riya))
    with SessionLocal() as db: assert db.get(M.KV, (PA.NS, cr["id"])) is None


def test_staff_say_yes_only_to_what_they_saw_and_a_copy_keeps_the_game(client, dated, admin, riya, cfg, monkeypatch):      # noqa: F811
    from app.providers import razorpay
    from app.routes_ad_creatives import AdCreative
    from tests.test_ad_creatives import setup, go_live, upload
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})
    _, cp = setup(client, admin, riya); go_live(client, admin, riya, cp); cfg(adsFestival=True, playableAd=True); new = f"/business/campaigns/{cp['id']}/creatives"
    body = {"title": "Lime soda", "body": "Cold lime soda for a hot day in town.", "cta": "Order now", "url": "https://soda.example.in", "format": "image", "media": [{"mediaId": upload(client, riya)}]}
    cr = ok(client.post(new, headers=riya, json=body)); p = f"/business/creatives/{cr['id']}"; ok(client.put(p + "/game", json={"game": "cold"}, headers=riya)); ok(client.post(p + "/submit", headers=riya))
    seen = lambda: next(x for x in ok(client.get("/admin/ad-review/creatives", headers=admin))["creatives"] if x["id"] == cr["id"])["version"]      # noqa: E731
    say = lambda v, a="approve": client.post(f"/admin/ads/creatives/{cr['id']}/review", json={"action": a, "note": "Not this", **({"version": v} if v else {})}, headers=admin)      # noqa: E731
    old = seen(); assert old == seen() and say(None).status_code == 409      # a game is never approved unseen
    marks = {old}
    for change in ({"title": "Lime soda two"}, {"body": "Another text about the same cold soda."}, {"url": "https://soda.example.in/2"}, {"media": [{"mediaId": "x"}]}, None):      # each part of what staff look at has a mark of its own
        with SessionLocal() as db:
            if change is None: g = db.get(M.KV, ("playableAd", cr["id"])); g.value = {"game": "wipe", "ok": False}
            else:
                for k, v in change.items(): setattr(db.get(AdCreative, cr["id"]), k, v)
            db.commit()
        r = say(old); assert r.status_code == 409 and say(old, "reject").status_code == 409; d = r.json()["detail"]; assert d["code"] == "ad_changed" and d["row"]["id"] == cr["id"] and d["row"]["version"] == seen(); marks.add(d["row"]["version"])
    assert len(marks) == 6 and d["row"]["game"] == "wipe" and d["row"]["title"] == "Lime soda two"
    with SessionLocal() as db: db.get(AdCreative, cr["id"]).media = [{"mediaId": body["media"][0]["mediaId"]}]; db.commit()
    assert say(seen()).status_code == 200
    copy = ok(client.post(p + "/copy", headers=riya, json={"campaignId": cp["id"]})); assert copy["game"] == "wipe" and copy["status"] == "draft"
    with SessionLocal() as db: assert db.get(M.KV, ("playableAd", copy["id"])).value == {"game": "wipe", "ok": False} and db.get(M.KV, ("playableAd", cr["id"])).value["ok"] is True      # the copy waits for staff
    cfg(playableAd=False); left = ok(client.post(p + "/copy", headers=riya, json={"campaignId": cp["id"]})); assert left["gameLeftOut"] is True and "game" not in left      # said, not silently lost
