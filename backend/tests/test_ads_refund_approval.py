"""Giving ad money back asks for a second person like every other refund, counted over all refunds of the campaign."""
import pytest
from app import models_ads as A
from app.db import SessionLocal
from tests.test_ad_creatives import setup, fake_provider  # noqa: F401
from tests.test_makerchecker import finance_staff, on
pytestmark = pytest.mark.usefixtures("dated")


def test_second_person(client, admin, riya):
    a, c = setup(client, admin, riya); on(client, admin, refundAbove=5000); fin = finance_staff(client); n = iter(range(99))
    with SessionLocal() as db: db.get(A.Campaign, c["id"]).spent = 9000; db.commit()
    back = lambda amt: client.post(f"/admin/campaigns/{c['id']}/refund", json={"amount": amt, "reason": "invalid clicks", "idempotencyKey": f"rf-appr-{next(n):03}"}, headers=admin)
    def given():
        with SessionLocal() as db: return sum(e.amount for e in db.query(A.AdWalletEntry).filter_by(campaign_id=c["id"], kind="refund"))
    wallet = lambda: client.get("/business/account", headers=riya).json()["wallet"]; was = wallet()
    assert back(3000).status_code == 200 and given() == 3000
    r = back(2000); assert r.status_code == 202 and given() == 3000                        # 3000 + 2000: splitting doesn't help
    url = f"/admin/approvals/requests/{r.json()['request']['id']}/approve"
    assert client.post(url, headers=admin).status_code == 403 and client.post(url, headers=fin).json()["status"] == "executed" and given() == 5000
    assert client.post(url, headers=fin).status_code == 409 and given() == 5000 and back(4001).status_code == 400 and wallet() == was + 5000
