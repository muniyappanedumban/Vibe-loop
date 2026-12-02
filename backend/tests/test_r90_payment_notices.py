"""R90 payment notices: the advertiser is told when a fixed-price campaign is paused for money (once per pause), when spend is refunded
(without finance's internal reason); a repeated top-up webhook tells nobody twice."""
from sqlalchemy import select
from app.db import SessionLocal
from app import models as M
from app.routes_money import mark_paid
from tests.test_ad_billing import setup, advertiser, campaign, impressions, fake_provider  # noqa: F401
import pytest
pytestmark = pytest.mark.usefixtures("dated")



def owner_titles(a_id):
    from app import models_ads as A
    db = SessionLocal()
    try:
        uid = db.get(A.Advertiser, a_id).owner_id
        return [n.title for n in db.scalars(select(M.Notice).where(M.Notice.user_id == uid, M.Notice.kind == "business"))]
    finally: db.close()


def test_refund_tells_the_advertiser(client, admin, riya):
    setup(client, admin)
    a = advertiser(client, admin, riya)
    cp = campaign(client, admin, riya)
    impressions(client, cp["id"], 2)
    r = client.post(f"/admin/campaigns/{cp['id']}/refund", json={"amount": 1, "reason": "invalid traffic", "idempotencyKey": "rf-note-0001"}, headers=admin)
    assert r.status_code == 200, r.text
    assert "Ad spend refunded" in owner_titles(a["id"])
    db = SessionLocal(); bodies = [n.body for n in db.scalars(select(M.Notice).where(M.Notice.title == "Ad spend refunded"))]; db.close()
    assert bodies and not any("invalid traffic" in x for x in bodies)       # finance's note stays internal


def test_topup_webhook_twice_tells_once(client, admin, riya):
    setup(client, admin)
    a = advertiser(client, admin, riya, topup=0)
    o = client.post("/business/wallet/topup", json={"amount": 100000}, headers=riya).json()
    db = SessionLocal(); mark_paid(db, o["orderId"], "razorpay"); db.commit(); mark_paid(db, o["orderId"], "razorpay"); db.commit(); db.close()
    assert owner_titles(a["id"]).count("Ad wallet topped up") == 1


def test_fixed_price_paused_for_money_once(client, admin, riya):
    from app import models_ads as A
    from app.routes_advertisers import start_if_due
    setup(client, admin)
    a = advertiser(client, admin, riya, topup=0)
    db = SessionLocal()
    now = M.now_ms()
    c = A.Campaign(id="cmp_r90n", advertiser_id=a["id"], name="Fixed", pricing="fixed", budget=200000, status="approved", start_at=now - 1000, end_at=now + 86_400_000)
    db.add(c); db.commit()
    start_if_due(db, c, now); db.commit()
    assert c.status == "paused"
    c.status = "approved"; start_if_due(db, c, now); db.commit()
    assert owner_titles(a["id"]).count("Campaign paused: add money") == 1     # still paused, told once
    db.close()
    assert client.post("/business/campaigns/cmp_r90n/resume", headers=riya).status_code == 200
    db = SessionLocal(); c = db.get(A.Campaign, "cmp_r90n"); start_if_due(db, c, M.now_ms()); db.commit(); db.close()
    assert owner_titles(a["id"]).count("Campaign paused: add money") == 2     # a new pause after a resume is told again
