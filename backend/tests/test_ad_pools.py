"""R170 (a): house campaigns of owned products on the one engine (features.adPools, OFF): staff only, reviewed, served, never charged or booked."""
from sqlalchemy import select, func
from app.db import SessionLocal
from app import models as M, models_ads as A
from app.config_resolver import BASE
from tests.conftest import login
from tests.test_adworks import on, business, fund, post, campaign  # noqa: F401
import pytest
pytestmark = pytest.mark.usefixtures("dated")


def test_house_campaign(client, admin, riya, monkeypatch):
    from app.cache import cache
    on(client, admin, cpmRate=20000, maxPerUserDay=10)
    now = M.now_ms(); acct = {"productId": "dendo", "productName": "Dendo", "ownerHandle": "@zoya.draws", "reason": "Dendo's own account for house ads"}
    assert client.post("/admin/adpools/house-account", json=acct, headers=admin).status_code == 404            # OFF
    monkeypatch.setitem(BASE["features"], "adPools", True); cache.clear()
    assert client.post("/admin/adpools/house-account", json=acct, headers=riya).status_code == 403             # staff only
    r = client.post("/admin/adpools/house-account", json=acct, headers=admin); assert r.status_code == 200, r.text
    assert client.post("/admin/adpools/house-account", json=acct, headers=admin).status_code == 409
    body = {"productId": "dendo", "name": "Order on Dendo", "startAt": now - 1000, "endAt": now + 86_400_000, "placements": ["feed"]}
    assert client.post("/admin/adpools/campaigns", json={**body, "placements": ["hush_inbox"]}, headers=admin).status_code == 400   # never Hush
    hc = client.post("/admin/adpools/campaigns", json=body, headers=admin).json(); assert hc["pool"] == "house" and hc["status"] == "pending"
    assert client.post(f"/admin/campaigns/{hc['id']}/review", json={"action": "approve"}, headers=admin).status_code == 200
    v = login(client, "u5@demo.vibeloop.app")
    assert client.get("/ads/slot?place=feed", headers=v).json()["ad"] is None                   # the feed serves external ads until staff give it to house
    assert client.put("/admin/adpools/inventory/feed", headers=admin, json={"pool": "house", "reason": "house ads on the feed"}).json()["pool"] == "house"
    ad = client.get("/ads/slot?place=feed", headers=v).json()["ad"]; assert ad and ad["campaignId"] == hc["id"]
    assert client.post(f"/ads/campaigns/{hc['id']}/event", json={"type": "impression", "token": ad["token"]}, headers=v).json()["cost"] == 0
    with SessionLocal() as db:
        c = db.get(A.Campaign, hc["id"]); assert c.impressions == 1 and c.spent == 0
        assert not db.scalar(select(func.count()).select_from(A.AdWalletEntry).where(A.AdWalletEntry.campaign_id == hc["id"]))
        from app import ad_pools as AP
        assert AP.campaign_pool(db, hc["id"]) == "house" and AP.campaign_pool(db, "cmp_nothing") == "external"
    lst = client.get("/admin/adpools", headers=admin).json(); assert lst["products"][0]["productId"] == "dendo" and lst["houseCampaigns"][0]["id"] == hc["id"]


def test_a_house_campaign_stops_with_its_product(monkeypatch):
    """Paused, inactive or not authorised in the product registry: not served. Switch off: not served."""
    from app import ad_pools as AP
    class C: id = "cmp_h"
    class DB:
        def __init__(s): s.info = {}
        def get(s, model, key): return type("R", (), {"value": {"pool": "house", "productId": "dendo"}})()
    monkeypatch.setattr(AP, "on", lambda db: True)
    for p, ok in (({"status": "active", "adAuthorised": True}, True), ({"status": "active", "adAuthorised": True, "paused": True}, False),
                  ({"status": "inactive", "adAuthorised": True}, False), ({"status": "active", "adAuthorised": False}, False), (None, False)):
        monkeypatch.setattr(AP, "product", lambda db, pid, p=p: p); assert AP.house_may_run(DB(), C) is ok, p
    monkeypatch.setattr(AP, "on", lambda db: False); monkeypatch.setattr(AP, "product", lambda db, pid: {"status": "active"}); assert AP.house_may_run(DB(), C) is False


def test_each_placement_serves_one_pool_unless_two_people_mix(client, admin, riya, monkeypatch):
    """External by default; set to house, an external campaign isn't served there (and house never falls through); mixed needs a second person."""
    from app.cache import cache
    from tests.test_acceptance_vibe_reach import live
    c = live(client, admin, riya)
    monkeypatch.setitem(BASE["features"], "adPools", True); cache.clear()
    v = login(client, "u5@demo.vibeloop.app"); slot = lambda: (client.get("/ads/slot?place=feed", headers=v).json()["ad"] or {}).get("campaignId")
    assert slot() == c["id"]                                                                   # external by default
    put = lambda h, pool: client.put("/admin/adpools/inventory/feed", headers=h, json={"pool": pool, "reason": "trying the pools here"})
    assert put(admin, "house").json()["pool"] == "house"; assert slot() is None                 # house-only: the external ad never fills it
    assert put(admin, "mixed").json().get("waitingFor")                                         # asked, not yet mixed
    assert put(admin, "mixed").status_code == 409                                               # the same person can't confirm
    assert client.get("/admin/adpools/inventory", headers=admin).json()["feed"]["pool"] == "house"
    assert put(admin, "external").json()["pool"] == "external"; assert slot() == c["id"]
    assert client.put("/admin/adpools/inventory/hush_inbox", headers=admin, json={"pool": "house", "reason": "trying the pools here"}).status_code == 400
