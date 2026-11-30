"""R26: one admin income view over every money stream, from the double-entry journal; role-guarded; viewing is audited; test mode left out."""
from app.db import SessionLocal
from app import models as M, journal as J
from app.routes_money import mark_paid
from tests.conftest import login


def paid_tip(amount=10000, test=False):
    with SessionLocal() as db:
        o = M.Order(id=M.nid("ord"), user_id="u4", kind="tip", ref_id="x", creator_id="usr_riya", amount=amount, provider="razorpay", test_mode=test)
        db.add(o); db.commit(); mark_paid(db, o.id, "razorpay"); db.commit()


def test_streams_come_from_the_books(client, admin):
    client.put("/admin/money/settings", json={"money": True, "tips": True, "platformFees": True}, headers=admin)
    paid_tip(10000)                         # 8% commission → 800 income
    paid_tip(10000, test=True)              # test mode: not income
    with SessionLocal() as db:
        J.post(db, "ad_spend", [("advertiser_wallet", "adv_x", 5000), ("revenue_ads", None, -5000)], idem="t-adspend-1", ref="c1")
        J.post(db, "platform_sale", [("gateway_clearing", None, 9900), ("revenue_subscription", None, -9900)], idem="t-sub-1", ref="o1"); db.commit()
    r = client.get("/admin/finance/income", headers=admin).json()
    s = {x["key"]: x["total"] for x in r["streams"]}
    assert s["revenue_commission"] == 800 and s["revenue_ads"] == 5000 and s["revenue_subscription"] == 9900 and r["total"] == 15700, r
    assert sum(m["total"] for m in r["byMonth"]) == 15700 and r["unit"] == "paise"
    t = client.get("/admin/finance/income?includeTest=true", headers=admin).json()
    assert t["total"] > r["total"]


def test_only_finance_readers_and_viewing_is_audited(client, admin, riya):
    assert client.get("/admin/finance/income", headers=riya).status_code == 403
    client.get("/admin/finance/income", headers=admin)
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "finance.income.view").count() >= 1
