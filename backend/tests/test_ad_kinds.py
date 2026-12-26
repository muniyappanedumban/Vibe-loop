"""What an ad may be about (ad_kinds, the admin's rule in the ads policy): a closed kind isn't sent, approved or shown, its business is told, and it goes on when the kind is open again."""
import pytest
from sqlalchemy import select
from app import models as M, models_ads as A
from app.db import SessionLocal
from tests.conftest import login
from tests.test_ad_creatives import DAY, fake_provider, go_live, setup  # noqa: F401  (fake_provider: the autouse payment stand-in)
from tests.test_ads_serve_gates import _ad
pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture
def rule(client, admin):
    def put(**about): return client.put("/admin/ads/policy", json={"about": about}, headers=admin)
    yield put
    put(closed=[], ask=False)

def _is(aid, category):
    with SessionLocal() as db: db.get(A.Advertiser, aid).category = category; db.commit()
def _about(cid, category):
    with SessionLocal() as db: c = db.get(A.Campaign, cid); c.targeting = {k: v for k, v in {**(c.targeting or {}), "category": category}.items() if v}; db.commit()
def _new(client, riya, **kw):
    now = M.now_ms(); return client.post("/business/campaigns", headers=riya, json={"name": "Second", "type": "profile_promotion", "budget": 60000, "startAt": now - 1000, "endAt": now + 7 * DAY, "placements": ["feed"], **kw}).json()

def test_a_closed_kind_stops_at_once_and_goes_on_later(client, admin, riya, rule):
    a, cp = setup(client, admin, riya); _is(a["id"], "food"); go_live(client, admin, riya, cp); v = login(client, "u5@demo.vibeloop.app")
    def told():
        with SessionLocal() as db: return [n.title.split(":")[0] for n in db.scalars(select(M.Notice).where(M.Notice.user_id == "usr_riya", M.Notice.route == "BusinessCampaign").order_by(M.Notice.at)) if (n.params or {}).get("id") == cp["id"]]
    try:
        assert client.get("/admin/ads/policy", headers=admin).json()["about"] == {"closed": [], "ask": False} and _ad(client, v)[1] is not None
        assert rule(closed=["travel"]).status_code == 200 and _ad(client, v)[1] is not None and told() == []      # another kind
        assert rule(closed=["food", "travel"]).status_code == 200 and _ad(client, v)[1] is None      # the ad names nothing: it counts as what the business is
        assert client.get("/business/ads/options", headers=riya).json()["about"]["closed"] == ["food", "travel"]
        _about(cp["id"], "education"); assert _ad(client, v)[1] is not None      # what the ad says comes first
        rule(closed=["education"]); assert _ad(client, v)[1] is None
        rule(closed=[]); assert _ad(client, v)[1] is not None and told() == ["Your ad isn't shown now", "Your ad isn't shown now", "Your ad is shown again"]
    finally: client.post(f"/business/campaigns/{cp['id']}/cancel", headers=riya)

def test_a_closed_kind_is_not_taken_and_ask_wants_an_answer(client, admin, riya, rule):
    a, cp = setup(client, admin, riya); _is(a["id"], "other"); cid = _new(client, riya, targeting={"countries": ["IN"], "category": "loans"})["id"]; send = lambda i: client.post(f"/business/campaigns/{i}/submit", headers=riya)      # noqa: E731
    try:
        rule(closed=["loans"]); r = send(cid); assert r.status_code == 409 and "loans and credit" in r.json()["detail"]
        rule(closed=[]); assert send(cid).status_code == 200
        rule(closed=["loans"]); assert client.post(f"/admin/campaigns/{cid}/review", json={"action": "approve"}, headers=admin).status_code == 409      # staff open the kind first
        rule(closed=[], ask=True); r = send(cp["id"]); assert r.status_code == 400 and r.json()["detail"].startswith("Say what this ad is about")      # neither the ad nor the business says it
        _is(a["id"], "food"); assert send(cp["id"]).status_code == 200      # now the business does
    finally:
        for i in (cid, cp["id"]): client.post(f"/business/campaigns/{i}/cancel", headers=riya)

def test_only_finance_staff_and_only_known_kinds(client, riya, rule):
    assert [rule(closed=["gambling"]).status_code, rule(closed="food").status_code, rule(ask=1).status_code, rule(open=["food"]).status_code] == [400] * 4      # money games can't even be named here
    assert client.put("/admin/ads/policy", json={"about": {"closed": ["food"]}}, headers=riya).status_code == 403
