"""R185: each feature key the area owners confirmed (.coord/R185_PLACE_KEYS.md) follows a place "off": off for a person in that
state, unchanged for a person elsewhere."""
from types import SimpleNamespace

import pytest

from app import location_rules as LR
from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app.feature_registry import META

pytestmark = pytest.mark.usefixtures("dated")
OWNER = SimpleNamespace(handle="owner")
NO_RULE = {"country": {}, "state": {}, "district": {}, "area": {}, "radius": []}
CONFIRMED = {
    "plans": ["subscriptions"],                                                        # vibeloop2
    "ads": ["ads", "adsManager"],                                                      # vibeloop4: serving, and the advertiser tool
    "language": ["feedLanguages", "languagePacks", "indicTyping", "phrasebook", "langDrafts", "languagePulse"],   # vibeloop2
    "business": ["glowBusiness", "hushBusiness", "businessPage", "businessPages", "businessPlans", "businessBuzz", "bizCatalog", "bizGreeting",
                 "bizLabels", "bizReplies", "bizStats", "bizPay", "bizWebhooks", "leadForms", "store"],      # vibeloop3 (owner) with vibeloop7
    "creator": ["creatorFees", "tips", "paidLoops", "rewardGift"],                    # vibeloop6; payouts left out: money already earned must still go out (owner decision)
}
KEYS = [k for ks in CONFIRMED.values() for k in ks]


def lives_in(uid, state):
    with SessionLocal() as db: db.get(M.User, uid).state = state; db.commit()


def switched_on(monkeypatch, key, seen=None):
    seen = seen if seen is not None else set()
    if key in seen: return
    seen.add(key); monkeypatch.setitem(BASE["features"], key, True)
    for dep in (META.get(key) or (None, None, None, []))[3]: switched_on(monkeypatch, dep, seen)


def rule(key, r):
    with SessionLocal() as db: LR.apply_rules(db, key, {**NO_RULE, **r}, OWNER)
    cache.clear()


def flag(client, h, key): return client.get("/app-config", headers=h).json()["features"].get(key)


@pytest.fixture
def riya_state():
    with SessionLocal() as db: was = db.get(M.User, "usr_riya").state
    yield
    lives_in("usr_riya", was)


@pytest.mark.parametrize("key", KEYS)
def test_a_confirmed_key_follows_a_place_off(client, riya, riya_state, monkeypatch, key):
    assert key in META, f"{key} is not a registered feature"
    switched_on(monkeypatch, key); cache.clear()
    try:
        rule(key, {"state": {"KA": "off"}})
        lives_in("usr_riya", "TN"); cache.clear()
        assert flag(client, riya, key) is True, f"{key} should stay on outside KA"
        lives_in("usr_riya", "KA"); cache.clear()
        assert flag(client, riya, key) is False, f"{key} should be off in KA"
    finally:
        rule(key, {})


ROUTES = [      # one real route per area: what a person in KA gets with "KA off", and that TN is not refused the same way
    ("plans", ["money", "subscriptions"], "subscriptions", "/money/plans", lambda r: r.status_code == 403),
    ("ads", ["adsManager"], "adsManager", "/business/campaigns", lambda r: r.status_code == 403 and r.json().get("feature") == "adsManager"),
    ("business", ["leadForms"], "leadForms", "/lead-forms", lambda r: r.status_code == 403),
    ("glow business", ["adsManager", "glowBusiness"], "glowBusiness", "/business/glow-settings", lambda r: r.status_code == 404 and r.json()["detail"] == "Not available"),
    ("creator", ["money", "creatorFees"], "creatorFees", "/me/earnings/fees", lambda r: r.status_code == 404 and r.json()["detail"] == "Not available"),
]


@pytest.mark.parametrize("area,on_keys,key,path,refused", ROUTES, ids=[r[0] for r in ROUTES])
def test_a_real_route_refuses_in_the_place(client, riya, riya_state, monkeypatch, area, on_keys, key, path, refused):
    for k in on_keys: switched_on(monkeypatch, k)
    cache.clear()
    try:
        rule(key, {"state": {"KA": "off"}})
        lives_in("usr_riya", "TN"); cache.clear()
        r = client.get(path, headers=riya)
        assert not refused(r), f"{area}: {path} refused outside KA: {r.status_code} {r.text[:120]}"
        lives_in("usr_riya", "KA"); cache.clear()
        r = client.get(path, headers=riya)
        assert refused(r), f"{area}: {path} not refused in KA: {r.status_code} {r.text[:120]}"
    finally:
        rule(key, {})
