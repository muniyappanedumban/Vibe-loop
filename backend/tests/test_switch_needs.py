"""A switch that is on must open its page. Each line of META says what a switch needs; here that is held against the real doors."""
import pytest

from app import main  # noqa: F401  every part has written its line
from app import feature_center as FC
from app import shop_admin as SA
from app.cache import cache
from app.config_resolver import BASE
from app.feature_registry import ALIASES, META, PAIR_KEYS, V2_KEYS
from app.switch_needs import ALSO

F = BASE["features"]
# switch: the first page that asks it. An id that nobody has answers "Not found", never "switched off" or "Not available".
DOORS = {
    "abuseRadar": "/admin/heat/kinds",
    "adPreCheck": "/business/campaigns/none/check", "adsEarnings": "/business/campaigns/none/earnings",
    "bizWeek": "/business/week", "entRji": "/ent/rji",
    "farmerMap": "/business-list?lat=11.66&lng=78.14", "leadBoard": "/lead-forms/none/board", "leadConsent": "/lead-forms/none/responses/none/consent",
    "leadCostAlert": "/lead-forms/none/cost-alert", "leadLeague": "/business/leads/league", "leadWaiting": "/business/leads/waiting", "linkStats": "/me/short-links",
    "matchRooms": "/matches", "partnerReviews": "/compare/products/none/reviews", "rajiCrew": "/raji/crew", "rajiLoopResearch": "/raji/research?q=tea",
    "rajiReplyDrafts": "/raji/replies", "rajiSkills": "/raji/skills", "rjiTools": "/rji/tools", "rjiVideoSearch": "/rji/tools/video-search?q=tea",
    "shopLiveMap": "/shop/live?lat=11.6&lng=78.1", "siteCheck": "/business/sites", "sitesBio": "/me/sites"}


SAVE = {
    "adCreditGift": ("POST", "/business/ads/gifts", {"to": "nobody", "amount": 100}), "adHealth": ("GET", "/business/campaigns/none/health", None),
    "autoEdits": ("GET", "/posts/none/suggest", None),
    "creatorRooms": ("POST", "/me/team/room", {}), "footfallAds": ("GET", "/business/campaigns/none/footfall", None),
    "groupStage": ("PUT", "/calls/group/none/stage", {}),
    "loopvibBusiness": ("PUT", "/business/me", {"on": True}), "maskedContact": ("POST", "/lead-forms/none/responses/none/reveal", None),
    "rajiGifts": ("POST", "/rji/life/gifts", {"likes": ["tea"], "budget": 5000}),
    "rajiScript": ("POST", "/raji/script", {"topic": "A morning at the tea stall"}), "shopHoods": ("PUT", "/towns/none/board/shop", {})}
# Doors where a second switch is only one way among others: the switch does work without it.
OTHER_WAY = {
    ("POST", "/ads/taglines/ideas"): "the lines are there without RAJI", ("PUT", "/me/avatar/pictures"): "the drawn people work without an own avatar",
    ("POST", "/media/doodle-sticker"): "clean shapes work without stickers",
    ("POST", "/me/festivals/sticker"): "the festival looks work without stickers",
    ("GET", "/business/studio-creatives"): "the studio copy works without the Ads Manager", ("POST", "/admin/lift/raji"): "staff only; the person's side works without RAJI",
    ("POST", "/conv/{cid}/party/quiz"): "joining a party works without the quiz", ("POST", "/rji/studio/plan-edit"): "the list of tools works without the plan",
    ("GET", "/business/invoices/{iid}/pdf"): "bills as files also serve buyers", ("GET", "/business/billing/statement"): "the same", ("GET", "/business/billing/receipts/{oid}/pdf"): "the same",
    ("GET", "/ent/rji"): "entRji is asked in words the reader can't follow; it names all three", ("POST", "/ent/rji/ask"): "the same",
    ("GET", "/business/plan-tiers"): "the plans have pages of their own", ("GET", "/raji/party/{cid}/suggest"): "the host's tools work without RAJI",
    ("GET", "/admin/finance/invoices.zip"): "each bill has its own file", ("GET", "/shop/compare/raji"): "comparing works without RAJI",
    ("GET", "/shop/products/{pid}/raji"): "reviews work without RAJI"}


def under(k: str) -> set[str]:
    out, more = {k}, [k]
    while more:
        for d in META.get(more.pop(), ("", "", "", []))[3]:
            if d not in out: out.add(d); more.append(d)
    return out


@pytest.fixture
def only(monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); first = dict(F)
    def put(on: set[str]):
        F.clear(); F.update({k: (first[k] or k in on) if isinstance(v, bool) else v for k, v in first.items()}); cache.clear()
    yield put
    F.clear(); F.update(first); cache.clear()


def test_every_need_is_a_switch_that_exists():
    known = {*F, *V2_KEYS, *PAIR_KEYS, *ALIASES, *META, *FC.addons()}
    assert {(k, d) for k, m in META.items() for d in m[3] if d not in known} == set()
    assert {k for k in ALSO if k not in F} == set()


def test_no_switch_waits_for_itself():
    assert [k for k in META if any(k in under(d) for d in META[k][3])] == []


@pytest.mark.parametrize("key", sorted(DOORS))
def test_a_switch_with_what_it_needs_opens_its_page(client, admin, riya, only, key):
    only(under(key)); path = DOORS[key]; h = admin if path.startswith("/admin") else riya
    x = client.get(path, headers=h); said = x.text.lower()
    assert x.status_code < 500 and not any(w in said for w in ("available", "switched off", "turned off")), (x.status_code, x.text[:200])
    if "/none" not in path and key not in ("bizWeek", "entRji"): assert x.status_code == 200, (x.status_code, x.text[:200])      # these two want a business first


def test_a_switch_stays_shut_without_what_it_needs(only):
    from app.feature_registry import apply
    for key, more in ALSO.items():
        for d in more:
            if F.get(d) is not False: continue
            f, _ = apply({**F, **{k: True for k in under(key)}, d: False}, {}, {}, None)
            assert f[key] is False, (key, d)


def test_parts_of_the_shop_say_the_shop():
    free = {"feeMore", "cancelRules"}      # they also stand outside the shop
    assert [k for k in SA.PARTS if k in META and k != "shop" and k not in free and "shop" not in under(k)] == []


def test_an_add_on_that_a_part_needs_comes_on_in_its_own_place(client, admin, only):
    from app import models as M
    from app.db import SessionLocal
    only(set())
    with SessionLocal() as db: r = db.get(M.KV, ("config", "base")); old = r.value if r else None
    try:
        with SessionLocal() as db: db.merge(M.KV(ns="config", key="base", value={**(old or {}), "addons": {"hush": {"chatStreak": False}}})); db.commit()
        cache.clear(); said = client.get("/admin/turn-on/flameBadges", headers=admin).json(); assert [x["key"] for x in said["also"]] == ["addons.hush.chatStreak"]
        done = client.put("/admin/turn-on/flameBadges", headers=admin); assert done.status_code == 200 and done.json()["on"] is True, done.text
        with SessionLocal() as db: v = db.get(M.KV, ("config", "base")).value; assert v["addons"]["hush"]["chatStreak"] is True and "addons.hush.chatStreak" not in v["features"]
        cache.clear(); assert client.get("/admin/turn-on/flameBadges", headers=admin).json()["also"] == []
    finally:
        with SessionLocal() as db:
            db.delete(db.get(M.KV, ("config", "base"))) if old is None else db.merge(M.KV(ns="config", key="base", value=old)); db.commit()
        cache.clear()


@pytest.mark.parametrize("key", sorted(SAVE))
def test_a_door_that_saves_opens_too(client, riya, only, key):      # 503: open, but no writer runs in a test
    only(under(key)); how, path, body = SAVE[key]; x = client.request(how, path, headers=riya, json=body); said = x.text.lower()
    assert x.status_code not in (405, 422) and (x.status_code < 500 or x.status_code == 503) and not any(w in said for w in ("available", "switched off", "turned off")), (x.status_code, x.text[:200])


def test_every_door_has_a_switch_that_names_the_others():
    """Read from the code: of the switches a door asks, one must need all the others, so that turning that one on opens it, or say "also needs" on the admin page."""
    from tests.door_reader import doors
    seen, bad = 0, []
    for how, path, ask in doors():
        off = {k for k in ask if F.get(k) is not True}; seen += bool(ask)
        if len(off) > 1 and (how, path) not in OTHER_WAY and not any(off <= under(k) for k in off) and not any("also need" in FC.about(k)["purpose"] for k in off): bad.append((how, path, sorted(off)))
    assert seen > 2000, "the reader no longer finds the switches"
    assert bad == [], "every page closed without it: name it in app/switch_needs.py; only this one: write 'also needs' in the switch's line"
