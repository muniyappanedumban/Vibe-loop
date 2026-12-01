"""R54 area plans on the existing subscriptions: OFF = as before; ON = offered only where activated (IN, a state, a zone); a live offer is
the same price on the list and at checkout; a plan not offered here can't be bought by a direct call; GST shown before purchase."""
import pytest
from app import config
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M
from tests.test_subs_lifecycle import setup, buy, fake_provider  # noqa: F401
from tests.conftest import plan_approved

pytestmark = pytest.mark.usefixtures("dated")


def ids(client, h): return [p["id"] for p in client.get("/money/plans", headers=h).json()]


def test_off_changes_nothing_on_limits_where_offered(client, admin, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); setup(client, admin)
    assert "plan_backstage" in ids(client, riya)
    monkeypatch.setitem(BASE["features"], "areaPlans", True)
    assert "plan_backstage" not in ids(client, riya)                                     # no areas yet = not offered
    assert client.put("/admin/money/plans/plan_backstage/meta", headers=admin, json={"areas": ["ZZ"]}).status_code == 422
    plan_approved(client, client.put("/admin/money/plans/plan_backstage/meta", headers=admin, json={"areas": ["KA"]}))
    with SessionLocal() as db: db.get(M.User, "usr_riya").state = "TN"; db.commit()
    assert "plan_backstage" not in ids(client, riya)
    assert client.post("/money/subscribe", headers=riya, json={"planId": "plan_backstage", "provider": "razorpay"}).status_code == 409   # plain words, pick another plan
    plan_approved(client, client.put("/admin/money/plans/plan_backstage/meta", headers=admin, json={"areas": ["TN"]}))
    assert "plan_backstage" in ids(client, riya)


def test_a_live_offer_is_the_list_price(client, admin, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); setup(client, admin)
    now = M.now_ms()
    plan_approved(client, client.put("/admin/money/plans/plan_backstage/meta", headers=admin, json={"offer": {"percent": 20, "startAt": now - 1000, "endAt": now + 86_400_000}}))
    p = next(x for x in client.get("/money/plans", headers=riya).json() if x["id"] == "plan_backstage")
    assert p["price"]["was"] and p["price"]["amount"] == p["price"]["was"] * 80 // 100 and p["price"]["offerEndsAt"]


def test_grandfathering_covers_only_the_plan_you_have(client, admin, riya, monkeypatch):
    """vibeloop5 HIGH: a subscriber can't switch into a plan not offered in their area and then renew it at base price."""
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); setup(client, admin)
    with SessionLocal() as db: db.add(M.Plan(id="plan_pro_test", name="Creator Pro", period="year", prices={"IN": 99900})); db.get(M.User, "usr_riya").state = "TN"; db.commit()
    buy()
    monkeypatch.setitem(BASE["features"], "areaPlans", True)
    plan_approved(client, client.put("/admin/money/plans/plan_pro_test/meta", headers=admin, json={"areas": ["KA"]}))
    assert client.post("/me/subscription/change", headers=riya, json={"planId": "plan_pro_test"}).status_code == 409
    plan_approved(client, client.put("/admin/money/plans/plan_pro_test/meta", headers=admin, json={"areas": ["TN"]}))
    assert client.post("/me/subscription/change", headers=riya, json={"planId": "plan_pro_test"}).status_code == 200
