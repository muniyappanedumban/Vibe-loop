"""The doors of older switches on the server (27 Dec): each part is closed by its own switch alone, and open again with it. What each part does in full stands in its own test."""
import json
from pathlib import Path

import pytest

from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_v6 import tok

F = BASE["features"]
CV = "cv_weekend"
PAGES = {"landingCompare": "compare", "landingPress": "press", "landingStatus": "status", "landingA11y": "accessibility", "landingPartners": "partners", "statePages": "statePages"}
TABS = {"searchTabPeople": "people", "searchTabPosts": "posts", "searchTabVideos": "videos", "searchTabHashtags": "hashtags", "searchTabBusinesses": "businesses"}
KINDS = {"blog": "blog", "news": "news", "appLinks": "links"}
WRITES = {"polls": {"text": "", "kind": "poll", "poll": {"q": "Tea?", "options": ["Yes", "No"]}}, "sendLater": {"text": "good morning"}}
PLANNED = ("glow.audio", "glow.comments", "glow.download", "glow.embed", "glow.passport", "glow.reactions", "glow.remix", "glow.video.long", "glow.video.short", "hush.connect", "hush.work")


@pytest.fixture
def sw(monkeypatch):
    from app.cache import cache
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    yield lambda **k: [monkeypatch.setitem(F, x, v) for x, v in k.items()]
    cache.clear()


@pytest.mark.parametrize("key", sorted(PAGES))
def test_a_page_of_the_website_goes_with_its_switch(client, sw, key):
    from app.web_properties import landing_modules_off
    def off():
        with SessionLocal() as db: return landing_modules_off(db)
    sw(**{k: True for k in PAGES}); assert PAGES[key] not in off()
    sw(**{key: False}); assert set(PAGES.values()) & set(off()) == {PAGES[key]}      # this one and no other


@pytest.mark.parametrize("key", sorted(KINDS))
def test_a_kind_of_page_is_closed_with_its_switch(client, admin, sw, key):
    slug = f"door-{key.lower()}"; r = client.post("/admin/pages", headers=admin, json={"slug": slug, "kind": KINDS[key], "title": "A door", "body": "Words of a page.", "published": True}); assert r.status_code == 200, r.text
    sw(**{key: True}); assert client.get(f"/pages/{slug}").status_code == 200
    sw(**{key: False}); assert client.get(f"/pages/{slug}").status_code == 403 and slug not in client.get("/pages").text


@pytest.mark.parametrize("key", sorted(TABS))
def test_a_tab_of_the_search_is_closed_with_its_switch(client, riya, sw, key):
    see = lambda t: client.get("/search/all", headers=riya, params={"q": "tea", "tab": t}).status_code
    sw(unifiedSearch=True, **{k: True for k in TABS}); assert see(TABS[key]) == 200
    sw(**{key: False}); assert see(TABS[key]) == 404 and all(see(t) == 200 for k, t in TABS.items() if k != key)


@pytest.mark.parametrize("key", sorted(WRITES))
def test_a_way_of_writing_is_refused_with_its_switch_off(client, riya, sw, key):
    body = {**WRITES[key], **({"sendAt": M.now_ms() + 3_600_000} if key == "sendLater" else {})}; send = lambda b: client.post(f"/conv/{CV}/messages", headers=riya, json=b).status_code
    sw(**{key: False}); assert send(body) == 403 and send({"text": "plain words"}) == 200
    sw(**{key: True}); assert send(body) == 200


def test_a_zap_is_refused_while_snaps_is_off(client, riya, sw):
    sw(snaps=False); r = client.post(f"/conv/{CV}/messages", headers=riya, json={"text": "", "kind": "snap", "attachment": {"url": "/media/x.jpg", "mime": "image/jpeg", "name": "x.jpg"}}); assert r.status_code == 403, r.text


def test_live_updates_are_refused_while_realtime_is_off(client, riya, sw):
    from app.realtime import _auth_claims
    sw(realtime=True); assert _auth_claims(tok(riya))[:3] == ("usr_riya", False, None)
    sw(realtime=False); assert _auth_claims(tok(riya))[2] == 4403


def test_nothing_goes_to_a_phone_while_push_is_off(client, sw):
    from app import push as P
    def why():
        with SessionLocal() as db: return P._gate(db, db.get(M.User, "usr_riya"), "usr_riya", "security", "New sign-in", "", {}, None, None, [])[0]
    sw(push=False); assert why() == "push_off"
    sw(push=True); assert why() != "push_off"


def test_visits_of_the_website_are_counted_only_while_the_switch_is_on(client, admin, sw):
    go = lambda: client.post("/public/site/visit", json={"site": "landing", "page": "/about"}).status_code; seen = lambda: client.get("/admin/site/visits", headers=admin)
    sw(siteVisits=False); assert go() == 204 and seen().status_code == 404
    sw(siteVisits=True); n = seen().json()["total"]["landing"]; assert go() == 204 and seen().json()["total"]["landing"] == n + 1


def test_the_page_of_a_business_needs_its_switch(client, sw):
    from app import business_site as B
    def on():
        with SessionLocal() as db: return B.on(db)
    sw(**{"publicSite.business": False}); assert not on() and client.get("/_site/b/adv_any").status_code == 404
    sw(**{"publicSite.business": True}); assert on()


def test_the_map_for_the_pin_comes_with_pinMove_only(client, riya, sw, monkeypatch):
    from app import map_shapes
    monkeypatch.setattr(map_shapes, "map_tiles", lambda db: {"url": "ours"}); sw(myPlaces=True, pinMove=False); assert client.get("/me/places", headers=riya).json()["map"] is None
    sw(pinMove=True); assert client.get("/me/places", headers=riya).json()["map"] == {"url": "ours"}


@pytest.mark.parametrize("service,key", [("address", "mapGoogleAddress"), ("picture", "mapGooglePicture")])
def test_each_use_of_the_second_map_has_its_own_no(client, service, key):
    from app import vibemap as V
    with SessionLocal() as db:
        assert V._stop(db, service, {key: True}) == "Google Maps is off" and V._stop(db, service, {"mapGoogle": True}) == "This part is off"
        assert V._stop(db, service, {"mapGoogle": True, key: True}) == "No Google key is saved"      # and then still a key, a price, a limit and a second person


@pytest.mark.parametrize("key,path", [("addons.glow.capsules", "/addons/capsules"), ("addons.glow.kudos", "/addons/kudos"), ("addons.hush.tab", f"/addons/convs/{CV}/tabs")])
def test_an_extra_is_closed_with_its_switch(client, riya, sw, monkeypatch, key, path):
    _, side, k = key.split("."); assert client.get(path, headers=riya).status_code == 200
    monkeypatch.setitem(BASE["addons"][side], k, False); assert client.get(path, headers=riya).status_code in (403, 404)


def test_the_link_check_is_listed_only_with_its_switch(client):
    from app import rji_tools as T
    assert [x for x in T.__dict__.values() if isinstance(x, tuple) and any(isinstance(y, tuple) and "rjiLinkCheck" in y for y in x)] and F["rjiLinkCheck"] is False


def test_planned_names_are_off_and_say_so():
    """Reserved names of the owner's first list: nothing reads them, so staff must see "planned" beside them and nobody a promise."""
    inv = json.loads((Path(__file__).parents[1] / "app/data/feature_inventory.json").read_text())
    for k in PLANNED: assert inv[k]["status"] == "planned" and "(planned" in inv[k]["name"] and F.get(k) is not True, k
