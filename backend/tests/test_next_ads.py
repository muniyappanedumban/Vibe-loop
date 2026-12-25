"""Next phase ads (next_ads.py): every part sits out while its switch is OFF; on, each narrows or orders only as written."""
from app import models as M
from app import models_ads as A
from app import next_ads as NA
from app.config_resolver import BASE
from app.db import SessionLocal
from app.activity import today
from tests.conftest import login
from tests.test_trust_safety import cfg

KEYS = ("electionSafe", "weatherAds", "regionalAdPacks", "districtAds", "budgetGuard", "festivalBooster", "footfallAds")


def _setup():
    with SessionLocal() as db:
        if not db.get(A.Advertiser, "na_a"):
            db.add(A.Advertiser(id="na_a", owner_id="usr_riya", business_name="B", email="b@e.com", category="food", status="verified")); db.flush()
            db.add(A.Campaign(id="na_c", advertiser_id="na_a", name="c", placements=["feed"], targeting={}, creative={}, budget=10_000, start_at=0, end_at=M.now_ms() + 9_999_999, status="active"))
        db.commit()


def test_off_by_default_and_each_rule_when_on(client, admin, riya, monkeypatch):
    _setup(); now = M.now_ms(); d = today(now)
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.state = "TN"; c = db.get(A.Campaign, "na_c")
        db.merge(M.KV(ns="adv_kind", key="na_a", value={"kind": "political"}))
        db.merge(M.KV(ns=NA.OWN, key="na_c", value={"weather": "rain", "pack": "south", "districts": ["Chennai"], "guardPct": 10, "festivalBoost": True}))
        db.merge(M.KV(ns=NA.NS, key="cfg", value={"elections": [{"state": "TN", "from": d, "to": d, "source": "ECI"}], "weather": {"TN": "rain"}, "packs": [{"id": "south", "states": ["TN"], "langs": []}], "festivalFactor": 1.4}))
        db.commit()
        assert all(BASE["features"][k] is False for k in KEYS)
        assert NA.keep(db, u, c, now) is None and NA.boost(db, u, c, now) == 1.0      # every switch OFF: nothing changes
    cfg(client, admin, {"features": {k: True for k in KEYS}})
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); c = db.get(A.Campaign, "na_c")
        assert NA.keep(db, u, c, now) == "electionQuiet"
        db.merge(M.KV(ns="adv_kind", key="na_a", value={"kind": "business"})); db.flush()
        assert NA.keep(db, u, c, now) == "district"          # weather and pack match; Riya's district is not Chennai
        u.profile = {**(u.profile or {}), "district": "Chennai"}; db.flush()
        assert NA.keep(db, u, c, now) is None
        db.add(A.AdEvent(campaign_id="na_c", user_id="usr_riya", kind="impression", dedupe="na-x", cost=1_000, day=d)); db.flush()
        assert NA.keep(db, u, c, now) == "budgetGuard"       # 10 % of 10,000 spent today
        u.state = "KA"; db.flush()
        assert NA.keep(db, u, c, now) == "weather"
        db.rollback()


def test_admin_and_owner_routes(client, admin, riya, monkeypatch):
    _setup(); cfg(client, admin, {"features": {k: True for k in KEYS}})
    bad = client.put("/admin/ads/next", headers=admin, json={"weather": {"ZZ": "rain"}, "reason": "test"})
    assert bad.status_code == 400
    ok = client.put("/admin/ads/next", headers=admin, json={"weather": {"tn": "rain"}, "packs": [{"id": "south", "name": "South", "states": ["TN"], "langs": ["ta"]}], "reason": "test"})
    assert ok.status_code == 200 and ok.json()["weather"] == {"TN": "rain"}
    assert client.put("/business/campaigns/na_c/next", headers=riya, json={"pack": "nope"}).status_code == 400
    r = client.put("/business/campaigns/na_c/next", headers=riya, json={"pack": "south", "guardPct": 50})
    assert r.status_code == 200 and r.json()["pack"] == "south" and r.json()["guardPct"] == 50
    other = login(client, "u1@demo.vibeloop.app")
    assert client.get("/business/campaigns/na_c/next", headers=other).status_code == 404       # only the advertiser's owner
    f = client.get("/business/campaigns/na_c/footfall", headers=riya)
    assert f.status_code == 200 and set(f.json()) == {"clicked", "ordered", "stores", "days"}
    assert [p["id"] for p in client.get("/ads/packs", headers=riya).json()["items"]] == ["south"]


def test_website_slots(client, admin):
    from tests.test_trust_safety import cfg
    assert client.get("/ads/web/web_watch").json() == {"ad": None}
    cfg(client, admin, {"features": {"webAds": True}})
    assert client.get("/ads/web/web_watch").json() == {"ad": None}          # slot still OFF
    r = client.put("/admin/ads/web", headers=admin, json={"slots": {"web_watch": True}, "reason": "test slot"})
    assert r.status_code == 200 and r.json()["slots"]["web_watch"] is True
    assert client.put("/admin/ads/web", headers=admin, json={"slots": {"chats": True}, "reason": "bad"}).status_code == 400
    assert client.get("/ads/web/web_watch").json()["ad"] is None            # nothing running
    assert client.post("/ads/web/web_watch/x/event", json={"type": "click", "token": "bad"}).json() == {"counted": False}


def test_a_campaign_rests_when_clicks_cost_too_much(client, admin, riya, monkeypatch):
    _setup(); cfg(client, admin, {"features": {"budgetGuard": True}}); now = M.now_ms(); d = today(now)
    r = client.put("/business/campaigns/na_c/next", headers=riya, json={"stopCpc": 100}); assert r.status_code == 200 and r.json()["resting"] is None
    assert client.put("/business/campaigns/na_c/next", headers=riya, json={"stopCpc": 5}).status_code == 422
    with SessionLocal() as db:
        c, o = db.get(A.Campaign, "na_c"), {"stopCpc": 100}
        def ev(k, kind, cost): db.add(A.AdEvent(campaign_id="na_c", user_id="usr_riya", kind=kind, dedupe=k, cost=cost, day=d)); db.flush()
        ev("cg-1", "impression", 499); assert NA.resting(db, c, o, d) is None                # not enough spent to judge
        ev("cg-2", "impression", 1); assert NA.resting(db, c, o, d) == "costGuard"          # 500 paise and no click
        [ev(f"cg-c{i}", "click", 0) for i in range(5)]; assert NA.resting(db, c, o, d) is None     # 5 clicks: exactly the most
        ev("cg-3", "impression", 1); assert NA.resting(db, c, o, d) == "costGuard"; db.rollback()
