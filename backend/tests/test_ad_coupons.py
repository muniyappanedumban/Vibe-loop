"""L1485 promo codes for ad credit: OFF = 404; a second person issues; caps (per use, uses, budget) and expiry; once per business;
the credit is a wallet entry "promo" with a balanced journal entry (marketing expense → advertiser wallet); never a plan coupon."""
import pytest
from sqlalchemy import select, func
from app import coupons as C, models as M, models_ads as A
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_ad_creatives import setup, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
DAY = 86_400_000


def body(code, **k): return {"code": code, "amount": 50_000, "max": 2, "startAt": M.now_ms() - 1000, "endAt": M.now_ms() + 9 * DAY, "reason": "launch week", **k}


def test_ad_coupons(client, admin, riya, monkeypatch):
    from tests.test_makerchecker import finance_staff
    adv, _ = setup(client, admin, riya)
    assert client.post("/business/promo", headers=riya, json={"code": "LAUNCH"}).status_code == 404                       # OFF
    monkeypatch.setitem(BASE["features"], "adCoupons", True); cache.clear()
    assert client.post("/admin/money/ad-coupons", headers=riya, json=body("LAUNCH")).status_code == 403
    for bad in ({"amount": 50}, {"max": 0}, {"amount": 5_000_000, "max": 100}, {"endAt": 1}): assert client.post("/admin/money/ad-coupons", headers=admin, json=body("LAUNCH", **bad)).status_code in (400, 422)
    r = client.post("/admin/money/ad-coupons", headers=admin, json=body("launch")); assert r.status_code == 202 and client.get("/admin/money/ad-coupons", headers=admin).json() == []
    assert client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=finance_staff(client), json={}).json()["status"] == "executed"
    assert client.post("/money/coupon", headers=riya, json={"code": "LAUNCH", "planId": "x"}).status_code in (404, 409)      # not a plan coupon
    with SessionLocal() as db: before = int(db.scalar(select(func.coalesce(func.sum(A.AdWalletEntry.amount), 0)).where(A.AdWalletEntry.advertiser_id == adv["id"])) or 0)
    g = client.post("/business/promo", headers=riya, json={"code": " launch"}); assert g.status_code == 200, g.text
    assert g.json()["credited"] == 50_000 and g.json()["wallet"] == before + 50_000
    assert client.post("/business/promo", headers=riya, json={"code": "LAUNCH"}).status_code == 409                       # once per business
    with SessionLocal() as db:
        from app.journal import JournalEntry, JournalLine
        e = db.scalar(select(JournalEntry).where(JournalEntry.idem == f"adpromo:LAUNCH:{adv['id']}"))
        lines = {(l.account, l.amount) for l in db.scalars(select(JournalLine).where(JournalLine.entry_id == e.id))}
        assert lines == {("adjustments_expense", 50_000), ("advertiser_wallet", -50_000)}
        assert db.scalar(select(A.AdWalletEntry.kind).where(A.AdWalletEntry.idem == f"promo:LAUNCH:{adv['id']}")) == "promo"
        v = db.get(M.KV, (C.ADNS, "LAUNCH")).value; v.update(used=2); db.get(M.KV, (C.ADNS, "LAUNCH")).value = dict(v); db.commit()
    assert client.post("/business/promo", headers=riya, json={"code": "NOPE1"}).status_code == 409
    assert client.delete("/admin/money/ad-coupons/LAUNCH?reason=ended early", headers=admin).json()["endedAt"]
