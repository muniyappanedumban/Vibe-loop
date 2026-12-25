"""vl5 26 Dec: money that never reached the books, the Business API monthly plan."""
import pytest
from sqlalchemy import select
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M
from app.journal import JournalEntry as JE
from tests.test_biz_api import setup, key, api
from tests.test_business_more import shop  # noqa: F401
from tests.test_hiring import verified_employer, _ads_manager  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


def test_affiliate_credit_is_booked_once(client):
    from app import affiliate_payout as AP, journal
    with SessionLocal() as db:
        AP._book(db, "usr_riya", 700, "aff:t1"); AP._book(db, "usr_riya", 700, "aff:t1"); AP._book(db, "usr_riya", -700, "aff:rev:t1"); db.commit()
        es = list(db.scalars(select(JE).where(JE.idem.in_(("jr:aff:t1", "jr:aff:rev:t1")))))
        assert len(es) == 2 and not journal.integrity_issues(db)      # once each, and balanced


def test_biz_api_month_plan_and_books(client, admin, riya, monkeypatch):
    oid, u1, uid = setup(client, admin, riya); client.put("/admin/biz-api/settings", headers=admin, json={"rule24h": False, "priceModel": "monthly", "monthPaise": 100, "msgPaise": None})
    client.post(f"/biz-api/{oid}/allow", headers=u1, json={}); k = key(client, riya, purposes=["inbox"])
    if k.get("test"): pytest.skip("test keys are never charged")
    from app.routes_advertisers import wallet, wallet_add
    with SessionLocal() as db: wallet_add(db, oid, "adjust", 1000, f"t:{oid}"); db.commit(); before = wallet(db, oid)
    send = lambda: client.post("/business-api/messages", headers=api(k), json={"to": uid, "text": "Hi"})
    assert send().status_code == 200
    with SessionLocal() as db: assert wallet(db, oid) == before      # switch OFF: nothing taken
    monkeypatch.setitem(BASE["features"], "bizApiMonthPlan", True)
    assert send().status_code == 200 and send().status_code == 200
    with SessionLocal() as db:
        assert wallet(db, oid) == before - 100      # once a month, not per message
        assert db.scalar(select(JE.id).where(JE.kind == "ad_spend", JE.idem.like("adspend:bizapi:month:%")))      # in the books
