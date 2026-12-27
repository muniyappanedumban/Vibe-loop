"""Switches of One Tap, places and travel, lifts, chats, businesses and the website, each by itself: with every other one of its group ON and this one OFF it is
closed, with it ON it works, and somebody it isn't for is refused. The groups' own tests turn them on together."""
import pytest
from app import lift as F, models as M, onetap_requests as Q
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_adworks import business
from tests.test_biz_tools import autos, chat
from tests.test_ideas26 import ALL as IDEAS, _post as video, people as folk      # noqa: F401
from tests.test_lift import lift, ok, want      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401
from tests.test_onetap_requests import ASKS, SHOP, world      # noqa: F401
from tests.test_travel import KOCHI, _post, on as places      # noqa: F401
from tests.test_r44_india_only import ads_on
pytestmark = pytest.mark.usefixtures("dated")


@pytest.fixture
def sw(monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    def turn(k, v):
        for n in (k, f"glow.{k}", f"hush.{k}"):
            if n in BASE["features"]: monkeypatch.setitem(BASE["features"], n, v)
        cache.clear()
    return turn


@pytest.mark.parametrize("kind,key", [("flights", "oneTapFlights"), ("hotels", "oneTapHotels"), ("grocery", "oneTapGrocery"), ("gifts", "oneTapGifts"), ("parcel", "oneTapParcel"), ("deals", "oneTapDeals")])
def test_a_one_tap_kind_by_itself(world, sw, kind, key):      # noqa: F811
    c, shop, u1 = world; assert Q.KINDS[kind] == key; send = lambda h, n: c.post("/onetap/requests", headers=h, json={"key": n * 20, "kind": kind, "shop": SHOP, "fields": ASKS.get(kind, {})}).status_code      # noqa: E731
    kinds = lambda h: c.get("/onetap/kinds", headers=h).json()["kinds"]; at = f"/onetap/shops?kind={kind}&town=Salem"      # noqa: E731
    sw(key, False); assert kind not in kinds(u1) and len(kinds(u1)) == 5 and c.get(at, headers=u1).status_code == 404 and send(u1, "a") == 404
    for k in Q.KINDS.values(): sw(k, k == key)
    assert kinds(u1) == [kind] and c.get(at, headers=u1).status_code == 200
    if kind != "deals": assert send(u1, "b") == 200 and send(shop, "c") >= 400      # not to one's own business
    with SessionLocal() as db: u = db.get(M.User, "u1"); u.profile = {**(u.profile or {}), "birthDate": "2012-01-01"}; db.commit()
    assert kinds(u1) == [] and send(u1, "d") == 404      # for known adults only


def _travel(client, h, pid): d = client.get(f"/travel/post/{pid}", headers=h).json(); return {p["key"] for p in d["parts"]} | ({"travelAbout"} if d["about"] else set()) | ({"travelStreet"} if d["street"] else set())

@pytest.mark.parametrize("key", ["travelAbout", "travelSights", "travelStays", "travelFood", "travelWays", "travelHelp", "travelStreet"])
def test_a_part_of_a_place_by_itself(client, admin, riya, places, sw, key):      # noqa: F811
    more = [{"id": f"w{n}", "name": x, "kind": k, "lat": 9.9672, "lng": 76.2402} for n, (x, k) in enumerate((("Boat Jetty", "ferry_terminal"), ("Town Hospital", "hospital")))]
    r = client.post("/admin/travel/places", headers=admin, json={**KOCHI, "places": [*KOCHI["places"], *more]}); assert r.status_code == 200, r.text
    pid = _post(); every = {"travelAbout", "travelSights", "travelStays", "travelFood", "travelWays", "travelHelp", "travelStreet"}; assert _travel(client, riya, pid) == every
    sw(key, False); assert _travel(client, riya, pid) == every - {key}
    for k in every: sw(k, k == key)
    assert _travel(client, riya, pid) == {key} and client.get(f"/travel/post/{_post(audience='circle')}", headers=login(client, "u4@demo.vibeloop.app")).status_code == 404


def test_the_link_to_another_map_by_itself(client, riya, places, sw):      # noqa: F811
    link = lambda: client.get("/travel/map", headers=riya).json()["googleLink"]; assert link() is True      # noqa: E731
    sw("travelGoogleLink", False); assert link() is False and client.get("/travel/map").status_code == 401


def test_far_trips_offers_and_planning_a_lift(lift, sw, monkeypatch):      # noqa: F811
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; hours = M.now_ms() + 5 * F.HOUR; least = want(x, offer=100, code=422)["detail"]["least"]
    for key, more in (("liftOffer", {"offer": least}), ("liftPlanned", {"laterAt": hours})):
        sw(key, False); assert "available here" in want(x, code=409, **more)["detail"]; sw(key, True); o = want(x, **more)
        assert x.c.get(f"/lift/orders/{o['id']}", headers=x.u2).status_code == 404; ok(x.c.post(f"/lift/orders/{o['id']}/cancel", headers=x.u, json={}))
    monkeypatch.setattr(F, "rule", (lambda real: lambda db, k, **a: 1 if k == "liftFarKm" else real(db, k, **a))(F.rule))
    sw("liftFar", False); assert "Far trips" in want(x, code=409)["detail"]; sw("liftFar", True); want(x)


def test_own_chat_lists(client, riya, sw):
    """chatLists is ON from the start; closed, no list can be made, and another person never sees mine."""
    make = lambda n: client.post("/me/chat-lists", headers=riya, json={"name": n}); assert make("College").status_code == 200      # noqa: E731
    sw("chatLists", False); assert make("Cricket").status_code == 403; sw("chatLists", True); assert len(make("Cricket").json()["lists"]) == 2
    assert client.get("/me", headers=login(client, "u4@demo.vibeloop.app")).json().get("settings", {}).get("chatLists") in (None, [])


def test_a_greeting_by_itself(client, admin, riya, sw):
    ads_on(client, admin); business(client, admin, riya); sw("bizAway", True); sw("bizGreeting", True)
    assert client.put("/me/biz-tools", headers=riya, json={"greeting": {"on": True, "text": "Namaste! We reply within the hour."}}).status_code == 200
    hi = lambda i: (c := chat(i, "usr_riya"), client.post(f"/conv/{c}/messages", headers=login(client, f"{i}@demo.vibeloop.app"), json={"text": "hi"}), autos(c))[2]      # noqa: E731
    sw("bizGreeting", False); assert hi("u5") == []; sw("bizGreeting", True); assert hi("u4") == ["greeting"]
    assert client.put("/me/biz-tools", headers=login(client, "u4@demo.vibeloop.app"), json={"greeting": {"on": True, "text": "x"}}).status_code in (403, 404)      # no business


def test_a_quotation_by_itself(client, admin, riya, sw):
    ads_on(client, admin); business(client, admin, riya); cid = chat("u5", "usr_riya"); ask = lambda h: client.post(f"/conv/{cid}/quotes", headers=h, json={"lines": [{"title": "Cake", "qty": 2, "paise": 50_000}], "gstPct": 5})      # noqa: E731
    sw("bizQuotes", False); assert ask(riya).status_code == 404; sw("bizQuotes", True); r = ask(riya); assert r.status_code == 200 and r.json()["total"] == 105_000, r.text
    q = f"/quotes/{r.json()['id']}"; assert client.get(q, headers=login(client, "u4@demo.vibeloop.app")).status_code == 404 and client.get(q, headers=login(client, "u5@demo.vibeloop.app")).json()["open"] is True
    assert ask(login(client, "u5@demo.vibeloop.app")).status_code in (403, 404)      # the customer sends none


@pytest.mark.parametrize("key", ["videoBuy", "shopWords", "waTaps"])
def test_a_shop_idea_by_itself(client, folk, sw, key):      # noqa: F811
    with SessionLocal() as db: db.add(M.Product(id="pr9", creator_id="usr_riya", title="Cotton saree", price=900, kind="physical", active=True)); db.commit()
    for k in IDEAS: sw(k, True)      # the real switches: test_ideas26 answers for them itself
    p = video("v9", canvas={"products": ["pr9"]}); me, other = folk["usr_riya"], folk["u1"]
    m, at, body = {"videoBuy": ("GET", f"/posts/{p}/buy", None), "shopWords": ("PUT", "/me/shop-words", {"on": True, "words": [{"word": "PRICE", "answer": "From 900"}]}), "waTaps": ("PUT", "/me/wa-button", {"phone": "98765 43210", "text": "Hello"})}[key]
    say = lambda h: client.request(m, at, headers=h, json=body)      # noqa: E731
    sw(key, False); assert say(me).status_code == 404; sw(key, True); assert say(other if key == "videoBuy" else me).status_code == 200 and say(None).status_code == 401
    if key == "waTaps": assert client.get("/users/usr_riya/wa-button", headers=other).json()["button"].keys() == {"path"}      # never the number
    if key == "shopWords": assert client.get("/me/shop-words", headers=other).json().get("words") in (None, [])      # each has their own


def test_the_circle_of_an_ad(client, admin, riya, sw):
    ads_on(client, admin); business(client, admin, riya); on = lambda: client.get("/business/ads/options", headers=riya).json()["on"]["circle"]      # noqa: E731
    sw("adsCircle", False); assert on() is False; sw("adsCircle", True); assert on() is True and client.get("/business/ads/options").status_code == 401


def test_vouches_by_themselves(client, riya, sw):
    sw("reviews", True); see = lambda: client.get("/users/u1/vouches", headers=riya).status_code; say = lambda i: client.post("/vouches", headers=riya, json={"userId": i, "rating": 5}).status_code      # noqa: E731
    sw("vouches", False); assert (see(), say("u3")) == (403, 403); sw("vouches", True); assert (see(), say("u3"), say("u2")) == (200, 200, 403)      # only for people one has met


@pytest.mark.parametrize("page,key", [("search", "landingSearch"), ("compare", "landingCompare"), ("press", "landingPress"), ("status", "landingStatus"), ("accessibility", "landingA11y"), ("partners", "landingPartners"), ("statePages", "statePages")])
def test_a_page_of_the_website_by_itself(client, admin, sw, page, key):
    from app.web_properties import LANDING_PAGES, landing_modules_off
    def off():
        with SessionLocal() as db: return set(landing_modules_off(db))
    for k in (*LANDING_PAGES.values(), "statePages"): sw(k, k != key)
    assert page in off()
    for k in (*LANDING_PAGES.values(), "statePages"): sw(k, k == key)
    assert page not in off() and not ({*LANDING_PAGES, "statePages"} - {page}) - off()


@pytest.mark.parametrize("key", ["learningCentre", "videoGuide", "captionGuide", "algorithmGuide", "audienceGrowth", "adsGuide"])
def test_a_guide_by_itself(client, admin, riya, sw, key):
    """The part's own switch, and beside it the Glow or Hush choice of the admin."""
    from app.learn_centre import GUIDE_SECTIONS
    r = client.put("/admin/config/base", headers=admin, json={"defaults": {"glow": {"sections": {k: True for k in GUIDE_SECTIONS}}, "hush": {"sections": {k: False for k in GUIDE_SECTIONS}}}}); assert r.status_code == 200, r.text
    see = lambda m="glow", h=riya: client.get(f"/learn/guides?module={m}&section={key}", headers=h).status_code      # noqa: E731
    for k in GUIDE_SECTIONS: sw(k, k != key)
    assert see() == 403
    for k in GUIDE_SECTIONS: sw(k, k == key)
    assert (see(), see("hush"), see("glow", None)) == (200, 403, 401)


@pytest.mark.parametrize("tool,key", [("picture", "magicPicture"), ("change", "magicChange")])
def test_a_picture_tool_that_waits_says_so(client, riya, sw, tool, key):
    """There is no engine for these two yet: switched on they are listed as not ready, and never as working."""
    sw("magicEdit", True); see = lambda: client.get("/media/magic-edit/tools?use=post", headers=riya).json()["tools"].get(tool)      # noqa: E731
    sw(key, False); assert see() is None; sw(key, True); assert see()["ready"] is False


def test_two_who_teach_each_other_and_a_capsule_for_two(client, folk, sw):      # noqa: F811
    a, teen = folk["usr_riya"], folk["u5"]
    for own, main, at in (("skillPairs", "skillSwap", "/skills/pairs"), ("capsulePair", "vibeCapsule", "/me/capsule-pairs")):
        for k in ("skillPairs", "skillSwap", "capsulePair", "vibeCapsule"): sw(k, k != own)
        assert client.get(at, headers=a).status_code == 404 and client.get(at).status_code == 401, own
        for k in ("skillPairs", "skillSwap", "capsulePair", "vibeCapsule"): sw(k, k in (own, main))
        assert client.get(at, headers=a).status_code == 200, own
    sw("skillSwap", True); sw("skillPairs", True); assert client.get("/skills/pairs", headers=teen).status_code == 403      # adults only


def test_the_dates_of_a_version_and_more_days_of_an_ad(client, admin, riya, sw):      # noqa: F811
    from tests.test_ad_creatives import setup
    _, cp = setup(client, admin, riya); more = lambda h: client.post(f"/admin/campaigns/{cp['id']}/more-days", headers=h, json={"days": 2, "reason": "Rain on two days"}).status_code      # noqa: E731
    seen = lambda: (client.get("/ads/allowed", headers=riya).json()["versionDates"], client.get("/admin/ad-review/meta", headers=admin).json()["moreDays"])      # noqa: E731
    sw("adsManager", True); sw("adsVersionDates", True); sw("adsMoreDays", False); assert seen() == (True, False) and more(admin) == 404
    sw("adsVersionDates", False); sw("adsMoreDays", True); assert seen() == (False, True) and more(admin) == 409 and more(riya) == 403      # a draft gets no days, and only staff give them


def test_shops_beside_a_product(client, riya, sw, monkeypatch):      # noqa: F811
    from app import routes_app_family as AF
    monkeypatch.setattr(AF, "live", lambda db: {"shops": {"a": {"name": "Sample", "search": "https://shop.example/search?q={q}", "enabled": True, "order": 1}}}); monkeypatch.setattr(AF, "_shown_here", lambda s, u: True)
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "birthDate": "1990-01-01", "teen": False}; db.commit()
    pid = _post(); at = f"/posts/{pid}/worthit"; sw("worthit", True); sw("worthitReviews", True); sw("worthitShops", False)
    with SessionLocal() as db: db.get(M.Post, pid).author_id = "usr_riya"; db.commit()
    r = client.put(at, headers=riya, json={"name": "Sample body trimmer", "url": "https://shop.example/a"}); assert r.status_code == 200, r.text
    assert client.get(f"{at}/shops", headers=riya).json()["shops"] == []
    sw("worthitReviews", False); sw("worthitShops", True); assert [s["id"] for s in client.get(f"{at}/shops", headers=riya).json()["shops"]] == ["a"] and client.get(f"{at}/shops").status_code == 401


def test_food_orders_in_one_tap(client, riya, sw, monkeypatch):      # noqa: F811
    from app import routes_onetap_orders as R
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "birthDate": "1990-01-01", "teen": False}; db.commit()
    monkeypatch.setattr(R, "in_area", lambda *a: True); apps = lambda: [x["app"] for x in client.get("/onetap/status", headers=riya).json()["apps"]]      # noqa: E731
    for k in ("oneTap", "oneTapOrders", "oneTapRide"): sw(k, True)
    sw("oneTapFood", False); assert apps() == ["ride"]
    sw("oneTapRide", False); sw("oneTapFood", True); assert apps() == ["food"] and client.get("/onetap/status").status_code == 401


@pytest.mark.parametrize("key,method,path", [("catalog", "GET", "/catalog10k/public"), ("loops", "POST", "/loops"), ("places", "GET", "/places/search?q=Salem")])
def test_a_first_part_can_be_closed(client, riya, sw, key, method, path):      # noqa: F811
    go = lambda: client.request(method, path, headers=riya, **({"json": {}} if method == "POST" else {}))      # noqa: E731
    sw(key, False); r = go(); assert r.status_code == 403 and r.json()["feature"] == key
    sw(key, True); r = go(); assert r.status_code < 500 and "feature" not in (r.json() if isinstance(r.json(), dict) else {})
