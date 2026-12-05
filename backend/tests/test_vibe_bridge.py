"""R167.19 VibeBridge (bg vibeloop8): one hub over the modules' own listings; nothing copied; parts follow their modules; leads only as a count."""
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # business and hiring are for adults; the seed's people have no date of birth
from app import models as M
from app.db import SessionLocal
from tests.test_trust_safety import cfg
from tests.test_hiring import live_job, verified_employer

@pytest.fixture(autouse=True)
def _ads_manager(monkeypatch):
    from app.config_resolver import BASE; monkeypatch.setitem(BASE["features"], "adsManager", True)      # verified_employer opens a business account

def test_off_by_default(client, riya):
    assert client.get("/bridge", headers=riya).status_code == 404

def test_own_choice_off(client, admin, riya, monkeypatch):
    cfg(client, admin, {"features": {"vibeBridge": True}})
    from app import feature_center
    monkeypatch.setattr(feature_center, "may", lambda db, u, key, *a, **k: key != "vibeBridge")
    assert client.get("/bridge", headers=riya).status_code == 404

def test_parts_are_the_modules_own_answers(client, admin, riya):
    verified_employer(client, admin, riya); j = live_job(client, admin, riya)
    cfg(client, admin, {"features": {"vibeBridge": True, "collabRequests": True, "shiftConnect": False, "skillSwap": False}})
    d = client.get("/bridge", headers=riya).json()
    assert d["jobs"] == client.get("/hiring/jobs", headers=riya, params={"limit": 5}).json()["items"] and j["id"] in [x["id"] for x in d["jobs"]]
    assert d["shifts"] is None and d["skills"] is None      # their modules are off: the part is left out
    assert d["collab"] == {"waiting": 0, "items": []}
    assert d["leads"] == {"newThisWeek": 0}                   # riya runs a business now: a count, never the leads themselves

def test_collab_off_and_no_business(client, admin, riya):
    cfg(client, admin, {"features": {"vibeBridge": True, "collabRequests": False}})
    d = client.get("/bridge", headers=riya).json()
    assert d["collab"] is None and d["leads"] is None

def test_hiring_turned_off_leaves_jobs_out(client, admin, riya, monkeypatch):
    cfg(client, admin, {"features": {"vibeBridge": True}})
    from app import user_app
    real = user_app.setting
    monkeypatch.setattr(user_app, "setting", lambda db, key, *a, **k: False if key == "hiring.enabled" else real(db, key, *a, **k))
    r = client.get("/bridge", headers=riya); assert r.status_code == 200 and r.json()["jobs"] is None

def test_leads_counts_only_this_week(client, admin, riya):
    verified_employer(client, admin, riya)
    cfg(client, admin, {"features": {"vibeBridge": True}})
    from app.routes_advertisers import my_adv
    from app.routes_ad_creatives import AdLead
    with SessionLocal() as db:
        a = my_adv(db, db.get(M.User, "usr_riya"))
        db.add_all([AdLead(creative_id="c1", campaign_id="k1", advertiser_id=a.id, user_id="u1", data="x"),
                    AdLead(creative_id="c1", campaign_id="k1", advertiser_id=a.id, user_id="u2", data="x", at=M.now_ms() - 8 * 86_400_000)]); db.commit()
    assert client.get("/bridge", headers=riya).json()["leads"] == {"newThisWeek": 1}

def test_leads_follow_the_leads_page(client, admin, riya):
    verified_employer(client, admin, riya)
    cfg(client, admin, {"features": {"vibeBridge": True, "adsManager": False}})
    assert client.get("/bridge", headers=riya).json()["leads"] is None      # Ads Manager off: the Leads page refuses, so does this
