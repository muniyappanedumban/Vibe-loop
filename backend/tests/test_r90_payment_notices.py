"""R90 payment notices: the advertiser is told when the wallet runs low (admin threshold, OFF by default), when a fixed-price campaign
is paused for money (once), when spend is refunded; a repeated top-up webhook tells nobody twice."""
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


def test_threshold_is_admin_set_and_off_by_default(client, admin):
    setup(client, admin)
    assert client.get("/admin/ads/policy", headers=admin).json().get("lowBalanceNotice", 0) == 0
    assert client.put("/admin/ads/policy", json={"lowBalanceNotice": -1}, headers=admin).status_code == 400
    assert client.put("/admin/ads/policy", json={"lowBalanceNotice": 100_000}, headers=admin).status_code == 200


def test_low_balance_once_then_rearmed_by_topup(client, admin, riya):
    setup(client, admin)
    client.put("/admin/ads/policy", json={"lowBalanceNotice": 10_000_000}, headers=admin)    # above any balance here: the first paid view crosses it
    a = advertiser(client, admin, riya, topup=500000)
    cp = campaign(client, admin, riya)
    impressions(client, cp["id"], 2)
    assert owner_titles(a["id"]).count("Ad wallet running low") == 1
    o = client.post("/business/wallet/topup", json={"amount": 100000}, headers=riya).json()
    db = SessionLocal(); mark_paid(db, o["orderId"], "razorpay"); db.commit(); mark_paid(db, o["orderId"], "razorpay"); db.commit(); db.close()
    assert owner_titles(a["id"]).count("Ad wallet topped up") == 2        # first top-up + this one; the repeated webhook adds none
    from app import ads_notices as AN       # the demo has two viewers, both already served: the next paid spend is called directly
    db = SessionLocal(); AN.after_spend(db, a["id"], 10_000_000); AN.after_spend(db, a["id"], 10_000_000); db.commit(); db.close()
    assert owner_titles(a["id"]).count("Ad wallet running low") == 2        # armed again by the top-up, once more only


def test_no_low_notice_while_off(client, admin, riya):
    setup(client, admin)
    a = advertiser(client, admin, riya, topup=500000)
    impressions(client, campaign(client, admin, riya)["id"], 2)
    assert "Ad wallet running low" not in owner_titles(a["id"])


def test_refund_tells_the_advertiser(client, admin, riya):
    setup(client, admin)
    a = advertiser(client, admin, riya)
    cp = campaign(client, admin, riya)
    impressions(client, cp["id"], 2)
    r = client.post(f"/admin/campaigns/{cp['id']}/refund", json={"amount": 1, "reason": "invalid traffic", "idempotencyKey": "rf-note-0001"}, headers=admin)
    assert r.status_code == 200, r.text
    assert "Ad spend refunded" in owner_titles(a["id"])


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
    c.status = "approved"; start_if_due(db, c, now); db.commit(); db.close()
    assert owner_titles(a["id"]).count("Campaign paused: add money") == 1
