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
    "abuseRadar": "/admin/heat/kinds", "adDailyHush": "/business/ads/yesterday/daily", "adEffects": "/business/ad-effects",
    "adPreCheck": "/business/campaigns/none/check", "adsEarnings": "/business/campaigns/none/earnings", "adworks.studioCreatives": "/business/studio-creatives",
    "adShare": "/me/income/rules", "viewIncome": "/me/income/calculator?views=1000", "billHush": "/me/transactions", "bizWeek": "/business/week", "entRji": "/ent/rji",
    "farmerMap": "/business-list?lat=11.66&lng=78.14", "leadBoard": "/lead-forms/none/board", "leadConsent": "/lead-forms/none/responses/none/consent",
    "leadCostAlert": "/lead-forms/none/cost-alert", "leadLeague": "/business/leads/league", "leadWaiting": "/business/leads/waiting", "linkStats": "/me/short-links",
    "matchRooms": "/matches", "partnerReviews": "/compare/products/none/reviews", "rajiCrew": "/raji/crew", "rajiLoopResearch": "/raji/research?q=tea",
    "rajiReplyDrafts": "/raji/replies", "rajiSkills": "/raji/skills", "rjiTools": "/rji/tools", "rjiVideoSearch": "/rji/tools/video-search?q=tea",
    "rjiWhen": "/rji/watches", "shopLiveMap": "/shop/live?lat=11.6&lng=78.1", "siteCheck": "/business/sites", "sitesBio": "/me/sites", "walkUnlock": "/shop/offers",
    "cashDelivery": "/shop/pay-ways"}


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
