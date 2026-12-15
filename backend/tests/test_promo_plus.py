"""Owner 15 Dec (preview f9c4d54b): admin promotions for our own products — new formats and places, switches OFF, rules, direct publishing."""
import pytest
from tests.test_promotions import staff, brand, P, act, live, slot, sid, place, IMG

FR = [{"url": "https://cdn.example.in/1.jpg", "kind": "image", "title": "One"}, {"url": "https://cdn.example.in/2.jpg", "kind": "image", "title": "Two"}]


def test_new_place_is_off_until_switched_on_and_carousel_needs_frames(client, admin, riya):
    rev = staff(client, "u5"); bid = brand(client, admin); place()
    assert client.post("/admin/promotions", json=P(bid, format="carousel", surfaces=["raji"]), headers=admin).status_code == 400
    p = live(client, admin, rev, P(bid, format="carousel", surfaces=["raji"], style={"frames": FR}))
    assert slot(client, riya, surface="raji") is None                       # new place: OFF
    assert client.put("/admin/promotions/settings", json={"places": {"raji": True}}, headers=admin).status_code == 200
    assert slot(client, riya, surface="raji") is None                       # the look (carousel) is OFF too
    assert client.put("/admin/promotions/settings", json={"looks": {"carousel": True}}, headers=admin).status_code == 200
    it = slot(client, riya, surface="raji"); assert it["id"] == p["id"] and len(it["frames"]) == 2
    client.put("/admin/promotions/settings", json={"enabled": False}, headers=admin)
    assert slot(client, riya, surface="raji") is None                       # a higher OFF wins
    client.put("/admin/promotions/settings", json={"enabled": True}, headers=admin)


def test_product_switch_days_and_gender_rules(client, admin, riya):
    rev = staff(client, "u5"); bid = brand(client, admin); place()
    p = live(client, admin, rev, P(bid, segment={"gender": "female"}))
    assert sid(client, riya) != p["id"]                                        # nothing told us her gender: never guessed
    assert client.post("/admin/promotions", json=P(bid, segment={"days": [9]}), headers=admin).status_code == 400
    assert client.post("/admin/promotions", json=P(bid, surfaces=["landing"], segment={"langs": ["ta"]}), headers=admin).status_code == 400


def test_publish_own_needs_its_switch_and_an_own_brand(client, admin):
    bid = brand(client, admin)
    pid = client.post("/admin/promotions", json=P(bid), headers=admin).json()["id"]
    assert client.post(f"/admin/promotions/{pid}/publish-own", headers=admin).status_code == 403
    client.put("/admin/promotions/settings", json={"ownDirect": True}, headers=admin)
    r = client.post(f"/admin/promotions/{pid}/publish-own", headers=admin); assert r.status_code == 200, r.text
    assert r.json()["status"] in ("live", "scheduled")
    client.put("/admin/promotions/settings", json={"ownDirect": False}, headers=admin)


def test_once_only_rest_between_views_not_interested_and_the_seen_report(client, admin, riya):
    from app.db import SessionLocal
    from app import promotions as PR
    from tests.test_promotions import send
    rev = staff(client, "u5"); bid = brand(client, admin); place(state="TN")
    once = live(client, admin, rev, P(bid, segment={"lifetimeCap": 1}))["id"]
    assert sid(client, riya) == once and sid(client, riya) is None
    rest = live(client, admin, rev, P(bid, segment={"everyHours": 6}, perUserDaily=20))["id"]
    assert sid(client, riya) == rest and sid(client, riya) is None
    with SessionLocal() as db:
        db.query(PR.PromotionEvent).filter_by(promotion_id=rest).update({"at": PR.PromotionEvent.at - 7 * 3_600_000}); db.commit()
    assert sid(client, riya) == rest
    act(client, admin, rest, "pause")
    free = live(client, admin, rev, P(bid, perUserDaily=20))["id"]
    assert sid(client, riya) == free and send(client, riya, free, "hide")["accepted"] == 1
    assert sid(client, riya) == free                                           # switch OFF: as before
    client.put("/admin/promotions/settings", json={"notInterested": True}, headers=admin)
    assert sid(client, riya) is None
    client.put("/admin/promotions/settings", json={"notInterested": False}, headers=admin)
    r = client.get(f"/admin/promotions/{rest}/seen", headers=admin).json()
    assert (r["views"], r["people"], r["repeatPeople"]) == (2, 1, 1) and r["byState"] == [{"name": "TN", "views": 2, "people": 1}] and r["history"][0]["views"] == 2
    assert r["byZone"] == [{"name": "India South", "views": 2, "people": 1}]
    from app import config_resolver as R
    with SessionLocal() as db:
        from app import models as M
        u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "pin": "641001"}; db.commit()
    mine = {"MY-PIN": {"name": "Our own area", "countries": [], "pins": ["641001"]}, **R.DEFAULT_ZONES}
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(R, "zones", lambda db: mine)
        assert client.get(f"/admin/promotions/{rest}/seen", headers=admin).json()["byZone"] == [{"name": "Our own area", "views": 2, "people": 1}]
    assert client.get(f"/admin/promotions/{free}/seen", headers=admin).json()["notInterested"] == 1
    assert client.get(f"/admin/promotions/{free}/seen", headers=riya).status_code == 403


def test_installed_rule_needs_the_phones_answer(client, admin, riya):
    from app.db import SessionLocal
    from app.routes_app_family import live as fam
    with SessionLocal() as db: prod = next(iter(fam(db)["apps"]))
    rev = staff(client, "u5"); bid = brand(client, admin); place()
    pid = live(client, admin, rev, P(bid, style={"product": prod}, segment={"installed": "no"}))["id"]
    assert sid(client, riya, installed="no") is None                           # the product is OFF
    client.put("/admin/promotions/settings", json={"products": {prod: True}}, headers=admin)
    assert sid(client, riya) is None and sid(client, riya, installed="yes") is None
    assert sid(client, riya, installed="no") == pid
    assert client.get(f"/admin/promotions/{pid}/seen", headers=admin).json()["notInstalled"] == 1
    client.put("/admin/promotions/settings", json={"products": {prod: False}}, headers=admin)


def test_signin_place_is_off_own_only_and_skippable(client, admin, monkeypatch):
    from app import config; from app.cache import cache; from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "campaignMirror", True); cache.clear()
    get = lambda place: client.get(f"/public/promos/web?place={place}").json()["item"]      # noqa: E731
    rev = staff(client, "u5"); bid = brand(client, admin)
    import pytest; from app import promo_plus as PP; from app.promotions import PromotionIn
    with pytest.raises(Exception, match="our own promotions only"): PP.validate(None, PromotionIn(**P(bid, klass="commercial", surfaces=["signin"])))
    pid = live(client, admin, rev, P(bid, surfaces=["signin"]))["id"]
    assert get("signin") is None
    client.put("/admin/promotions/settings", json={"places": {"signin": True}}, headers=admin)
    assert get("signin")["id"] == pid and get("web") is None and get("landing") is None
    client.put("/admin/promotions/settings", json={"places": {"signin": False}}, headers=admin); assert get("signin") is None
