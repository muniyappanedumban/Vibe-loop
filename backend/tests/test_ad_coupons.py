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
    again = client.post("/business/promo", headers=riya, json={"code": "LAUNCH"}); assert again.status_code == 409          # once per business
    assert again.json()["detail"] == client.post("/business/promo", headers=riya, json={"code": "NOPE1"}).json()["detail"]   # same answer as a wrong code
    from app.biz_access import need_for; assert need_for("POST", "/business/promo") == "owner"      # no workspace member redeems
    with SessionLocal() as db:
        from app.journal import JournalEntry, JournalLine
        e = db.scalar(select(JournalEntry).where(JournalEntry.idem == f"adpromo:LAUNCH:{adv['id']}"))
        lines = {(l.account, l.amount) for l in db.scalars(select(JournalLine).where(JournalLine.entry_id == e.id))}
        assert lines == {("adjustments_expense", 50_000), ("advertiser_wallet", -50_000)}
        assert db.scalar(select(A.AdWalletEntry.kind).where(A.AdWalletEntry.idem == f"promo:LAUNCH:{adv['id']}")) == "promo"
        v = db.get(M.KV, (C.ADNS, "LAUNCH")).value; v.update(used=2); db.get(M.KV, (C.ADNS, "LAUNCH")).value = dict(v); db.commit()
    assert client.post("/business/promo", headers=riya, json={"code": "NOPE1"}).status_code == 409
    assert client.delete("/admin/money/ad-coupons/LAUNCH?reason=ended early", headers=admin).json()["endedAt"]


def test_promo_is_a_discount_on_the_monthly_invoice(client, admin, riya):
    """tab vibeloop3: promo 500 and spend 800 in one month → billed (and taxed) on 300; unused promo carries into the next month."""
    from app.routes_ad_billing import issue, inv_json
    from app.routes_advertisers import month_range
    adv, _ = setup(client, admin, riya)
    s1 = month_range("2026-09")[0] + 3 * DAY; s2 = month_range("2026-10")[0] + 3 * DAY
    with SessionLocal() as db:
        for kind, amt, at, k in (("promo", 50_000, s1, "p1"), ("spend", -80_000, s1, "s1"), ("promo", 50_000, s2, "p2"), ("spend", -30_000, s2, "s2")):
            db.add(A.AdWalletEntry(advertiser_id=adv["id"], kind=kind, amount=amt, idem=f"t:{k}", at=at))
        db.commit()
        a = db.get(A.Advertiser, adv["id"])
        inv = issue(db, a, "2026-09", "t"); db.commit()
        assert (inv.gross, inv.taxable) == (30_000, 30_000) and inv_json(inv, db)["promoDiscount"] == 50_000      # promo 500, spend 800 → billed on 300
        assert issue(db, a, "2026-10", "t") is None; db.commit()      # promo 500 ≥ spend 300: nothing billed
        assert db.get(M.KV, ("money", f"adPromoLeft:{adv['id']}")).value["n"] == 20_000      # 200 carries over
        assert issue(db, a, "2026-10", "t") is None and db.get(M.KV, ("money", f"adPromoLeft:{adv['id']}")).value["n"] == 20_000      # a rerun takes nothing twice
