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
    now = M.now_ms(); acct = {"productId": "vibeloop", "productName": "VibeLoop", "ownerHandle": "@zoya.draws", "reason": "VibeLoop's own account for house ads"}
    assert client.post("/admin/adpools/house-account", json=acct, headers=admin).status_code == 404            # OFF
    monkeypatch.setitem(BASE["features"], "adPools", True); cache.clear()
    # vibeloop1 (8 Dec): the engine serves only a product the app registry knows and that is active; "vibeloop" is registered but inactive
    # by default. This test makes that one product active, so the house path is what is tested; the registry has its own tests.
    from app import ad_pools as AP
    monkeypatch.setattr(AP, "product", lambda db, pid: {"id": pid, "name": "VibeLoop", "status": "active", "paused": False, "adAuthorised": True} if pid == "vibeloop" else None)
    assert client.post("/admin/adpools/house-account", json=acct, headers=riya).status_code == 403             # staff only
    r = client.post("/admin/adpools/house-account", json=acct, headers=admin); assert r.status_code == 200, r.text
    assert client.post("/admin/adpools/house-account", json=acct, headers=admin).status_code == 409
    body = {"productId": "vibeloop", "name": "Order on VibeLoop", "startAt": now - 1000, "endAt": now + 86_400_000, "placements": ["feed"]}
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
    lst = client.get("/admin/adpools", headers=admin).json(); assert lst["products"][0]["productId"] == "vibeloop" and lst["houseCampaigns"][0]["id"] == hc["id"]


def test_a_house_campaign_stops_with_its_product(monkeypatch):
    """Paused, inactive or not authorised in the product registry: not served. Switch off: not served."""
    from app import ad_pools as AP
    class C: id = "cmp_h"
    class DB:
        def __init__(s): s.info = {}
        def get(s, model, key): return type("R", (), {"value": {"pool": "house", "productId": "vibeloop"}})()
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


def test_the_real_registry_is_asked_and_a_broken_one_is_not_hidden(monkeypatch):
    """vibeloop4 HIGH: product() asks app_family (the ProductRegistry) when it exists; only a missing module falls back; an error inside it shows."""
    import sys, types
    from app import ad_pools as AP
    fake = types.ModuleType("app.app_family"); fake.product = lambda db, pid: {"id": pid, "status": "active", "adAuthorised": False}
    monkeypatch.setitem(sys.modules, "app.app_family", fake)
    assert AP.product(None, "nxaride") == {"id": "nxaride", "status": "active", "adAuthorised": False}
    class C: id = "cmp_r"
    class DB:
        def __init__(s): s.info = {}
        def get(s, model, key): return type("R", (), {"value": {"pool": "house", "productId": "vibeloop"}})()
    monkeypatch.setattr(AP, "on", lambda db: True); assert AP.house_may_run(DB(), C) is False          # not authorised in the registry: no delivery
    def boom(db, pid): raise ImportError("inside the registry")
    fake.product = boom
    with pytest.raises(ImportError): AP.product(None, "nxaride")


def test_no_business_route_and_no_outcome_charge_for_a_house_campaign(client, admin, riya, monkeypatch):
    """vibeloop4 MED: an outcome is never billed to a house campaign; the house account's holder can't change it through /business routes."""
    from app.cache import cache
    from app import ad_outcomes as AO
    on(client, admin, cpmRate=20000, maxPerUserDay=10)
    monkeypatch.setitem(BASE["features"], "adPools", True); cache.clear(); now = M.now_ms()
    client.post("/admin/adpools/house-account", headers=admin, json={"productId": "vibeloop", "productName": "VibeLoop", "ownerHandle": "@zoya.draws", "reason": "VibeLoop's own account for house ads"})
    hc = client.post("/admin/adpools/campaigns", headers=admin, json={"productId": "vibeloop", "name": "Order on VibeLoop", "startAt": now, "endAt": now + 86_400_000}).json()
    with SessionLocal() as db: assert AO.bill(db, db.get(A.Campaign, hc["id"]), "lead", "r1") is None
    h = login(client, "u4@demo.vibeloop.app")      # @zoya.draws holds the house account
    assert client.post(f"/business/campaigns/{hc['id']}/pause", headers=h).status_code == 403
    assert client.get(f"/business/campaigns/{hc['id']}/report", headers=h).status_code == 403


def test_controltower_overview(client, admin, riya, monkeypatch):
    """R170 (d): one read over the existing modules; house and external counted apart; reviewers may read, businesses may not."""
    from tests.test_acceptance_vibe_reach import live
    c = live(client, admin, riya)
    r = client.get("/admin/controltower", headers=admin).json()
    assert r["ExternalCampaigns"]["campaigns"] >= 1 and r["HouseCampaigns"]["campaigns"] == 0 and "spent" not in r["HouseCampaigns"]
    assert r["InventoryControl"]["feed"] == "external" and "hush_inbox" not in r["InventoryControl"] and r["switches"]["adPools"] is False
    assert client.get("/admin/controltower", headers=riya).status_code == 403
    assert "externalSpent" in r["RevenueControl"]                                               # the owner reads money
    with SessionLocal() as db: db.get(M.User, "u6").role = "campaign_reviewer"; db.commit()      # reviews only: no finance.read
    rv = client.get("/admin/controltower", headers=login(client, "u6@demo.vibeloop.app")).json()
    assert "spent" not in rv["ExternalCampaigns"] and "externalSpent" not in rv["RevenueControl"]     # vibeloop4 LOW: no money for a reviewer
