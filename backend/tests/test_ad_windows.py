"""How long an ad gets the credit, per campaign goal: shorter than 7 days after a click and 1 day after a view, never longer. ("/business/" turns the Ads Manager on here.)"""
from app import models as M, models_ads as A, routes_ad_measure as ME
from app.db import SessionLocal
from tests.conftest import login
from tests.test_ad_measure import DAY, _admin_personalization_on, campaign, fake_provider, pytestmark, setup  # noqa: F401

def test_each_goal_has_its_own_time(client, admin, riya):
    a = setup(client, admin, riya); put = lambda v: client.put("/admin/ads/policy", json={"windows": v}, headers=admin).status_code  # noqa: E731
    old, new = campaign(client, admin, riya, "Old")["id"], campaign(client, admin, riya, "New")["id"]; now = M.now_ms(); u = "u4"; client.put("/me/ad-preferences", json={"personalized": True}, headers=login(client, "u4@demo.vibeloop.app"))
    with SessionLocal() as db:
        db.get(A.Campaign, new).objective = "leads"; db.get(A.Campaign, old).objective = "clicks"
        for cid, kind, ago in ((new, "click", 3), (old, "click", 5)): db.add(A.AdEvent(campaign_id=cid, user_id=u, kind=kind, at=now - ago * DAY, day="x", dedupe=f"w{cid}"))
        db.commit()
    def got(hint=None, clicked=None, at=now):
        with SessionLocal() as db: return ME.attribute(db, a["id"], db.get(M.User, u), at, hint, clicked)
    assert got() == (new, "click")                                                          # nothing set: the newest within 7 days
    assert put({"leads": {"clickDays": 2, "viewDays": 0}}) == 200 and got() == (old, "click")      # its own time is over, the older one's isn't
    assert put({"leads": {"clickDays": 2, "viewDays": 0}, "clicks": {"clickDays": 2, "viewDays": 1}}) == 200 and got() == (None, "none")
    assert got(new, now - DAY) == (new, "click") and got(new, now - 3 * DAY) == (None, "none")      # a click id follows the same time
    assert client.get("/business/measure", headers=riya).json()["attribution"]["goals"]["leads"] == {"clickDays": 2, "viewDays": 0}
    assert {put(v) for v in ({"leads": {"clickDays": 8, "viewDays": 0}}, {"leads": {"clickDays": 1, "viewDays": 2}}, {"x": {"clickDays": 1, "viewDays": 0}}, {"leads": {"clickDays": True, "viewDays": 0}}, [])} == {400}
    put({})
