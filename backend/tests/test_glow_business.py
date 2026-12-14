"""R169 5.2 and §7: a business's own Glow settings (OFF until the admin turns glowBusiness on), each asked where it lives; plan tier slots with no prices of their own."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_adworks import business, on as ads_on
pytestmark = pytest.mark.usefixtures("dated")

def feats(monkeypatch, *ks):
    from app.cache import cache
    for k in ks: monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()

def test_settings_are_the_business_own_and_asked(client, admin, riya, monkeypatch):
    ads_on(client, admin); a = business(client, admin, riya)
    assert client.get("/business/glow-settings", headers=riya).status_code == 404                     # OFF
    feats(monkeypatch, "glowBusiness")
    s = client.get("/business/glow-settings", headers=riya).json()["settings"]
    assert len(s) == 20 and all(x["on"] for x in s) and s[0]["label"] == "Public Business Identity"
    assert client.put("/business/glow-settings", headers=riya, json={"nope": False}).status_code == 400
    assert client.put("/business/glow-settings", headers=login(client, "u1@demo.vibeloop.app"), json={"customerEnquiries": False}).status_code in (403, 404)
    r = client.put("/business/glow-settings", headers=riya, json={"customerEnquiries": False, "creatorPartnerships": False}).json()
    assert {x["key"]: x["on"] for x in r["settings"]}["customerEnquiries"] is False
    from app import glow_business as GB
    with SessionLocal() as db: assert GB.allows(db, a["id"], "customerEnquiries") is False and GB.allows(db, a["id"], "publicVisibility") is True
    monkeypatch.setitem(BASE["features"], "glowBusiness", False); from app.cache import cache; cache.clear()
    with SessionLocal() as db: assert GB.allows(db, a["id"], "customerEnquiries") is True                  # admin OFF: nothing narrows

def test_plan_tiers_are_slots_staff_fill(client, admin, riya, monkeypatch):
    assert client.get("/business/plan-tiers", headers=riya).status_code == 404
    feats(monkeypatch, "businessPlans")
    t = client.get("/business/plan-tiers", headers=riya).json()["tiers"]
    assert [x["tier"] for x in t] == ["starter", "growth", "pro", "enterprise", "advertiser"] and all(x["plan"] is None for x in t)      # nothing until staff put a plan there
    with SessionLocal() as db:
        p = M.Plan(id="plan_biz_pro_t", name="Business Pro", period="month", prices={"IN": 99900}, active=True); db.add(p); db.commit(); pid = p.id
    assert client.put(f"/admin/money/plans/{pid}/meta", headers=admin, json={"type": "individual", "tier": "pro"}).status_code == 422
    assert client.put(f"/admin/money/plans/{pid}/meta", headers=admin, json={"type": "business", "tier": "pro"}).status_code == 200
    assert next(x for x in client.get("/business/plan-tiers", headers=riya).json()["tiers"] if x["tier"] == "pro")["plan"]["id"] == pid

def test_a_business_shows_its_own_open_town(client, admin, riya, monkeypatch):
    ads_on(client, admin); a = business(client, admin, riya); feats(monkeypatch, "glowBusiness")
    with SessionLocal() as db:
        mine = M.Town(name="Chai lovers", owner_id="usr_riya", open=True); other = M.Town(name="Someone else's", owner_id="u1", open=True); db.add_all([mine, other]); db.commit(); m, o = mine.id, other.id
    assert client.put("/business/community", headers=riya, json={"townId": o}).status_code == 404
    assert client.put("/business/community", headers=riya, json={"townId": m}).json()["community"]["name"] == "Chai lovers"
    from app import glow_business as GB, models_ads as A
    with SessionLocal() as db: assert GB.community_of(db, db.get(A.Advertiser, a["id"]), db.get(M.User, "u1"))["id"] == m
    client.put("/business/glow-settings", headers=riya, json={"businessCommunities": False})
    with SessionLocal() as db: assert GB.community_of(db, db.get(A.Advertiser, a["id"]), db.get(M.User, "u1")) is None

def test_discovery_and_enquiries_follow_the_business_settings(client, admin, riya, monkeypatch):
    """Business Discovery off: not in /companies; Customer Enquiries off: 409. Only while glowBusiness is on (Postgres JSON path)."""
    from tests.test_hiring import verified_employer
    from tests.test_v5 import set_features
    oid = verified_employer(client, admin, riya); set_features(client, admin, businessPages=True)
    u1 = login(client, "u1@demo.vibeloop.app"); ids = lambda: [x["id"] for x in client.get("/companies", headers=u1).json()["items"]]      # noqa: E731
    assert oid in ids()
    feats(monkeypatch, "glowBusiness")
    assert client.put("/business/glow-settings", headers=riya, json={"businessDiscovery": False, "customerEnquiries": False}).status_code == 200
    assert oid not in ids()
    assert client.post(f"/companies/{oid}/enquiries", headers=u1, json={"subject": "Bulk order", "message": "We'd like 200 units next month.", "topic": "sales"}).status_code == 409
