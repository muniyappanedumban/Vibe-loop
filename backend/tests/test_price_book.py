"""HGV2-07 price book: Appendix B seeded active, drafts → publish → versions → rollback, server quote, confirm step, receipts."""
import pytest
from app.db import SessionLocal
from app import models as M
from app import price_book as PB


@pytest.fixture()
def sandbox(monkeypatch):
    import app.sandbox as S
    monkeypatch.setattr(S, "SANDBOX_MONEY", True)
    return S

def _pay(client, r):
    client.post(r["payUrl"][r["payUrl"].index("/sandbox/"):], data={"result": "paid"})


def test_appendix_b_seeded_active(client, riya, admin):
    r = client.get("/pricing").json()
    codes = {i["code"]: i for i in r["items"]}
    every = {i["code"]: i for i in client.get("/admin/prices", headers=admin).json()["items"]}
    assert len(every) == len(PB.SEED) and r["gstInclusive"] and r["minDirect"] == 1000
    # only the approved amounts are live (develop's tests/test_pricing_policy.py, owner spec 28 Nov); the rest exist as disabled sandbox SKUs
    assert set(codes) == {c for c, i in every.items() if i["active"]} and set(codes) < set(every)
    assert codes["jobs.individual_job_posting"]["price"] == 500
    assert codes["verification.company_verification_review"]["price"] == 4900 and codes["verification.company_verification_review"]["refundable"]
    assert every["company_installs.target_1000000_installations"]["price"] == 999900 and not every["company_installs.target_1000000_installations"]["active"]
    assert codes["installs.target_10_installations"]["note"] == "Target, not guaranteed"
    assert [i["price"] for i in r["items"] if i["section"] == "credit_packs"] == [1000, 2500, 5000, 10000, 25000, 50000, 100000]
    assert client.get("/pricing?section=meetings").json()["items"][0]["section"] == "meetings"


def test_quote_is_server_priced_and_merges_lines(client, riya):
    q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": "jobs.individual_job_posting", "qty": 2},
                                                                      {"code": "jobs.individual_job_posting"}, {"code": "credit_packs.mini_package"}]}).json()
    assert [(x["code"], x["qty"], x["amount"]) for x in q["lines"]] == [("jobs.individual_job_posting", 3, 1500), ("credit_packs.mini_package", 1, 1000)]
    assert q["subtotal"] == q["total"] == 2500 and q["discount"] == 0 and q["payDirect"]
    assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": "nope"}]}).status_code == 400
    assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": "jobs.individual_job_posting", "qty": 0}]}).status_code == 422
    assert client.post("/pricing/quote", json={"items": [{"code": "jobs.individual_job_posting"}]}).status_code == 401


def test_small_amounts_go_through_credit_packs(client, riya, sandbox):
    q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": "jobs.individual_job_posting"}]}).json()
    assert not q["payDirect"] and "credit pack" in q["message"]
    assert client.post(f"/pricing/quotes/{q['id']}/confirm", headers=riya, json={}).status_code == 409


def test_confirm_pay_receipt(client, riya, admin, sandbox):
    q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": "credit_packs.basic_package"}]}).json()
    u4 = {"Authorization": "Bearer x"}
    assert client.post(f"/pricing/quotes/{q['id']}/confirm", headers=u4, json={}).status_code == 401
    r = client.post(f"/pricing/quotes/{q['id']}/confirm", headers=riya, json={}).json()
    assert r["provider"] == "sandbox" and r["testMode"]
    assert client.post(f"/pricing/quotes/{q['id']}/confirm", headers=riya, json={}).status_code == 409  # one order per quote
    assert client.get(f"/me/service-orders/{r['orderId']}/receipt", headers=riya).status_code == 409   # not paid yet
    mine = client.get("/me/service-orders", headers=riya).json()
    assert mine[0]["id"] == r["orderId"] and mine[0]["lines"][0]["status"] == "pending"
    _pay(client, r)
    rc = client.get(f"/me/service-orders/{r['orderId']}/receipt", headers=riya).json()
    assert rc["total"] == 2500 and rc["lines"][0]["status"] == "paid" and rc["testMode"] and rc["receiptNo"] == f"VL-{r['orderId']}"
    assert client.get(f"/me/service-orders/{r['orderId']}/receipt", headers=admin).status_code == 404  # someone else's


def test_expired_quote_refused(client, riya, sandbox):
    q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": "credit_packs.basic_package"}]}).json()
    db = SessionLocal(); db.get(PB.ServiceQuote, q["id"]).expires_at = 1; db.commit(); db.close()
    assert "expired" in client.post(f"/pricing/quotes/{q['id']}/confirm", headers=riya, json={}).json()["detail"]


def test_drafts_publish_versions_rollback(client, riya, admin, sandbox):
    code = "jobs.individual_job_posting"
    assert client.put(f"/admin/prices/{code}", headers=riya, json={"price": 700}).status_code == 403
    assert client.put(f"/admin/prices/{code}", headers=admin, json={"price": 50}).status_code == 422  # below ₹1
    q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": "credit_packs.basic_package"}]}).json()
    d = client.put(f"/admin/prices/{code}", headers=admin, json={"price": 700}).json()
    assert d["draft"] == {"price": 700} and d["price"] == 500
    assert client.get("/pricing?section=jobs").json()["items"][0]["price"] == 500  # draft isn't live
    client.put("/admin/prices/jobs.part_time_job_posting", headers=admin, json={"active": False})
    p = client.post("/admin/prices/publish", headers=admin, json={"note": "launch tweak"}).json()
    assert p["version"] == 2 and set(p["published"]) == {code, "jobs.part_time_job_posting"}
    live = {i["code"]: i for i in client.get("/pricing").json()["items"]}
    assert live[code]["price"] == 700 and "jobs.part_time_job_posting" not in live
    assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": "jobs.part_time_job_posting"}]}).status_code == 400
    assert "changed" in client.post(f"/pricing/quotes/{q['id']}/confirm", headers=riya, json={}).json()["detail"]  # old book
    assert client.post("/admin/prices/publish", headers=admin, json={}).status_code == 409
    rb = client.post("/admin/prices/rollback", headers=admin, json={"version": 1}).json()
    assert rb["version"] == 3
    live = {i["code"]: i for i in client.get("/pricing").json()["items"]}
    assert live[code]["price"] == 500 and "jobs.part_time_job_posting" in live
    assert [v["version"] for v in client.get("/admin/prices/versions", headers=admin).json()] == [3, 2, 1]
    db = SessionLocal()
    assert db.query(M.Audit).filter(M.Audit.action.in_(("price.publish", "price.rollback", "price.draft"))).count() >= 4
    db.close()


def test_drop_draft(client, admin):
    client.put("/admin/prices/leads.lead_report_export", headers=admin, json={"price": 900})
    assert client.delete("/admin/prices/leads.lead_report_export/draft", headers=admin).json()["draft"] is None
    assert client.get("/admin/prices", headers=admin).json()["drafts"] == 0


def test_paid_services_are_adults_only(client, riya):
    db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "teen": True}; db.commit(); db.close()
    try:
        assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": "credit_packs.basic_package"}]}).status_code == 403
    finally:
        db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.profile = {k: v for k, v in (u.profile or {}).items() if k != "teen"}; db.commit(); db.close()


def test_verification_fee_refunded_when_not_reviewed(client, riya, sandbox):
    from app import models_recon as RR
    from sqlalchemy import select
    q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": "verification.company_verification_review"}, {"code": "credit_packs.mini_package"}]}).json()
    r = client.post(f"/pricing/quotes/{q['id']}/confirm", headers=riya, json={}).json()
    db = SessionLocal()
    assert PB.refund_unreviewed(db, r["orderId"], "expired") is None  # not paid yet
    db.close(); _pay(client, r); db = SessionLocal()
    got = PB.refund_unreviewed(db, r["orderId"], "expired past SLA"); db.commit()
    assert got["amount"] == 4900  # only the refundable ₹49 line, not the credit pack
    assert PB.refund_unreviewed(db, r["orderId"], "again") is None  # idempotent
    rows = db.scalars(select(RR.Refund).where(RR.Refund.order_id == r["orderId"])).all()
    assert len(rows) == 1 and rows[0].status == "requested" and rows[0].requested_by == "system:price_book"
    db.close()
