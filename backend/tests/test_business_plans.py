"""R153 business plans: marked by staff, listed apart, raise the owner's business limits only while the switch is on."""
from app import models as M, models_ads as A
from app.business_plans import limit
from app.db import SessionLocal
from tests.test_org import biz
from tests.test_v5 import set_features
import pytest
pytestmark = pytest.mark.usefixtures("dated")
@pytest.fixture(autouse=True)
def _ads_manager(monkeypatch):
    from app.config_resolver import BASE; monkeypatch.setitem(BASE["features"], "adsManager", True)


def test_plan_raises_limits(client, admin, riya, monkeypatch):
    from app.config_resolver import BASE
    from app import config; from app.cache import cache; monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()      # the limit is read through the cached config
    biz(client, admin, riya); client.put("/admin/money/settings", json={"money": True, "ads": True, "subscriptions": True}, headers=admin)
    uid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        db.merge(M.Plan(id="plan_biz", name="Shop", perks=[], period="month", prices={"IN": 10000}, active=True, sort=9))
        db.merge(M.KV(ns="plans", key="meta:plan_biz", value={"type": "business"})); db.merge(M.KV(ns="plan_features", key="plan_biz", value={"keys": ["business_team"]})); db.commit()
    ids = lambda q="": {p["id"] for p in client.get(f"/money/plans{q}", headers=riya).json()}
    assert "plan_biz" not in ids() and ids("?type=business") == set()      # switch off: offered to nobody
    set_features(client, admin, businessPlans=True)
    assert "plan_biz" not in ids() and ids("?type=business") == {"plan_biz"}
    monkeypatch.setitem(BASE["limits"], "businessPlanSeats", 12)
    with SessionLocal() as db:
        adv = db.query(A.Advertiser).filter_by(owner_id=uid).one(); assert limit(db, adv, "business_team", 5) == 5      # no plan
        db.add(M.Subscription(id="sub_biz", user_id=uid, plan_id="plan_biz", order_id="o_biz", status="active", renews_at=M.now_ms() + 86_400_000)); db.commit()
        assert limit(db, adv, "business_team", 5) == 12 and limit(db, adv, "business_team", 20) == 20 and limit(db, adv, "business_updates", 5) == 5
    assert "plan_biz" in ids()      # whoever has it sees it under My plan
    assert client.get("/org", headers=riya).json()["seats"] == 12
    set_features(client, admin, businessPlans=False)
    with SessionLocal() as db: assert limit(db, db.query(A.Advertiser).filter_by(owner_id=uid).one(), "business_team", 5) == 5
