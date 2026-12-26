"""What was left of the owner's promotions text (16 Dec): every year, subtitles, swipes, installs after a tap, a product's own states and languages, link check."""
import datetime as dt
from types import SimpleNamespace as N
import pytest
from fastapi import HTTPException
from app import models as M, promo_plus as PP
from app.db import SessionLocal
from tests.test_promotions import staff, brand, P, live, slot, place, DEV
from tests.test_promo_plus import FR

ms = lambda *a: int(dt.datetime(*a, tzinfo=PP.IST).timestamp() * 1000)      # noqa: E731


def test_every_year_moves_to_the_same_days_next_year():
    p = N(start_at=ms(2026, 12, 30), end_at=ms(2027, 1, 3), style={"yearly": True}); go = lambda *a: PP.window(p, ms(*a))      # noqa: E731
    assert go(2027, 1, 1) == (p.start_at, p.end_at)                                             # this time is still on
    assert go(2027, 6, 1) == (ms(2027, 12, 30), ms(2028, 1, 3)) == go(2028, 1, 2)                 # across the new year
    assert go(2030, 1, 4) == (ms(2030, 12, 30), ms(2031, 1, 3))
    leap = N(start_at=ms(2028, 2, 29), end_at=ms(2028, 3, 1), style={"yearly": True}); assert PP.window(leap, ms(2028, 6, 1))[0] == ms(2029, 2, 28)
    once = N(start_at=ms(2026, 1, 1), end_at=ms(2026, 1, 2), style={}); assert PP.window(once, ms(2027, 6, 1)) == (once.start_at, once.end_at)


def test_every_year_needs_both_dates_and_a_short_time(client, admin):
    bid = brand(client, admin); day = 86_400_000; t = M.now_ms(); make = lambda **k: client.post("/admin/promotions", json=P(bid, style={"yearly": True}, **k), headers=admin); post = lambda **k: make(**k).status_code      # noqa: E731
    assert post() == 400 and post(startAt=t, endAt=t + 61 * day) == 400 and make(startAt=t, endAt=t + 5 * day).json()["style"]["yearly"] is True


def test_subtitles_are_read_line_by_line_and_follow_the_language(client, admin, riya):
    assert PP.subs("0:01 One\n\n1:05 Two") == [{"at": 1, "text": "One"}, {"at": 65, "text": "Two"}]
    for bad in ("One", "0:75 x", "0:05 a\n0:05 b"):
        with pytest.raises(HTTPException): PP.subs(bad)
    rev = staff(client, "u5"); bid = brand(client, admin); place()
    assert client.post("/admin/promotions", json=P(bid, style={"subs": "no time"}), headers=admin).status_code == 400
    live(client, admin, rev, P(bid, style={"subs": "0:01 Hello", "words": {"ta": {"title": "Vanakkam", "subs": "0:01 Vanakkam", "on": True}}}, perUserDaily=20))
    def said(lang):
        with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "lang": lang}; db.commit()
        return slot(client, riya)["subs"][0]["text"]
    assert said("ta") == "Vanakkam" and said("hi") == "Hello"


def test_swipes_and_installs_after_a_tap_are_counted(client, admin, riya):
    from app.promotions import PromotionEvent as E
    rev = staff(client, "u5"); bid = brand(client, admin); place()
    client.put("/admin/promotions/settings", json={"looks": {"carousel": True}}, headers=admin)
    pid = live(client, admin, rev, P(bid, format="carousel", style={"frames": FR}, perUserDaily=20))["id"]; assert slot(client, riya)["id"] == pid
    ev = lambda i, t: {"eventId": f"ev_left_{pid}_{i}", "promoId": pid, "type": t, "deviceId": DEV}      # noqa: E731
    assert client.post("/promos/events", json={"events": [ev(1, "swipe"), ev(2, "click")]}, headers=riya).json()["accepted"] == 2
    seen = lambda: client.get(f"/admin/promotions/{pid}/seen", headers=admin).json()      # noqa: E731
    d = seen(); assert (d["swipes"], d["swiped"], d["installedAfter"]) == (1, 1, 0)
    with SessionLocal() as db:
        at = db.query(E).filter_by(promotion_id=pid, type="click").one().at
        for t, x in (("inst_no", at - 5), ("inst_yes", at + 5)): db.add(E(event_id=f"srv_{pid}_{t}", promotion_id=pid, user_id="usr_riya", type=t, day="2026-12-16", at=x))
        db.commit()
    assert seen()["installedAfter"] == 1 and "Swiped" in client.get(f"/admin/promotions/{pid}/seen.csv", headers=admin).text


def test_a_product_is_promoted_only_in_its_own_states_and_languages(monkeypatch):
    from app import routes_app_family as AF
    app = {"where": {"scope": "regions", "states": ["TN"], "cities": []}, "product": {"langs": ["ta"]}}; monkeypatch.setattr(AF, "live", lambda db: {"apps": {"x": app}})
    ok = lambda st, lang: PP.product_here(None, N(style={"product": "x"}), N(state=st, city="", profile={"lang": lang}))      # noqa: E731
    assert ok("TN", "ta") and not ok("KA", "ta") and not ok("", "ta") and not ok("TN", "hi") and PP.product_here(None, N(style={}), None)


def test_link_check_says_which_address_opens(client, admin, riya, monkeypatch):
    from app import link_preview, routes_app_family as AF
    real = AF.live; monkeypatch.setattr(AF, "live", lambda db: {**real(db), "apps": {"x": {"name": "X", "android": {"url": "https://good.example/a"}, "web": {"url": "https://bad.example/"}}}})
    def fetch(db, url):
        if "bad" in url: raise HTTPException(422, "That page couldn't be read")
        return {"title": "Good"}
    monkeypatch.setattr(link_preview, "fetch", fetch)
    assert client.get("/admin/app-family/apps/x/links", headers=riya).status_code == 403 and client.get("/admin/app-family/apps/none/links", headers=admin).status_code == 404
    r = client.get("/admin/app-family/apps/x/links", headers=admin).json()["items"]; assert [(i["platform"], i["ok"]) for i in r] == [("android", True), ("web", False)]


def test_a_website_promotion_shows_only_on_its_own_pages(client, admin, monkeypatch):
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "campaignMirror", True)
    rev = staff(client, "u5"); bid = brand(client, admin); body = lambda **st: P(bid, surfaces=["landing"], style=st)      # noqa: E731
    client.put("/admin/promotions/settings", json={"places": {"landing": True}}, headers=admin)
    try:
        assert client.post("/admin/promotions", json=body(pages=["prices"]), headers=admin).status_code == 400
        get = lambda q="": (client.get("/public/promos/web?place=landing" + q).json()["item"] or {}).get("id")      # noqa: E731
        hush = live(client, admin, rev, body(pages=["hush"]))["id"]; assert get("&page=hush") == hush and get("&page=raji") is None and get() != hush
        home = live(client, admin, rev, body())["id"]; assert get() == home and get("&page=hush") == hush and get("&page=glow") is None
        biz = live(client, admin, rev, body(pages=["business", "about"]))["id"]; assert get("&page=business") == biz == get("&page=about") and get("&page=creators") is None and get() == home
        loc = live(client, admin, rev, body(pages=["local"]))["id"]; assert get("&page=local") is None      # idea 12: madeInDharmapuri is off
        monkeypatch.setitem(BASE["features"], "madeInDharmapuri", True); assert get("&page=local") == loc and get() == home
    finally: client.put("/admin/promotions/settings", json={"places": {"landing": False}}, headers=admin)


def test_after_a_tap_is_counted_only_while_its_switch_is_on(client, admin, riya):
    from app.models_ads import Advertiser
    rev = staff(client, "u5"); bid = brand(client, admin); place(); put = lambda **k: client.put("/admin/promotions/settings", json=k, headers=admin).status_code      # noqa: E731
    pid = live(client, admin, rev, P(bid, surfaces=["home", "landing"], perUserDaily=20))["id"]; assert slot(client, riya)["id"] == pid
    ev = lambda i, t: client.post("/promos/events", json={"events": [{"eventId": f"ev_tap_{pid}_{i}", "promoId": pid, "type": t, "deviceId": DEV}]}, headers=riya).json()["accepted"]      # noqa: E731
    site = lambda what, i=pid: client.post("/public/promos/count", json={"id": i, "what": what}).status_code      # noqa: E731
    seen = lambda: {k: v for k, v in client.get(f"/admin/promotions/{pid}/seen", headers=admin).json().items() if k in ("visited", "businessAfter", "siteTaps", "siteSignups")}      # noqa: E731
    assert ev(1, "click") == 1 and ev(2, "visit") == 0 and site("tap") == 204 and set(seen().values()) == {0}
    assert put(tapResults=True) == 200
    try:
        assert ev(3, "visit") == 1 and site("tap") == site("tap") == site("signup") == site("tap", "prm_none") == 204 and site("other") == 422
        with SessionLocal() as db:
            if not db.query(Advertiser).filter_by(owner_id="usr_riya").first(): db.add(Advertiser(owner_id="usr_riya", business_name="After", email="a@example.com", category="food", at=M.now_ms() + 1000)); db.commit()
        assert seen() == {"visited": 1, "businessAfter": 1, "siteTaps": 2, "siteSignups": 1}
    finally: put(tapResults=False)


def test_our_own_apps_on_the_phone_need_the_switch_and_the_persons_yes(client, admin, riya, monkeypatch):
    from app import ads_auction
    from app.routes_app_family import live as fam
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); ask = lambda: PP.phone_apps(db, u, "nxaride,spy", "vibeloop")      # noqa: E731
        assert "nxaride" in fam(db)["apps"] and ask() is None
        client.put("/admin/promotions/settings", json={"appCheck": True}, headers=admin); db.expire_all()
        try:
            monkeypatch.setattr(ads_auction, "personalized", lambda *a: False); assert ask() is None
            monkeypatch.setattr(ads_auction, "personalized", lambda *a: True); assert ask() == {"nxaride": "yes", "vibeloop": "no"}      # an app that isn't ours is dropped
        finally: client.put("/admin/promotions/settings", json={"appCheck": False}, headers=admin)
