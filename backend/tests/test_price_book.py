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


def test_appendix_b_seeded_active(client, riya):
    r = client.get("/pricing").json()
    codes = {i["code"]: i for i in r["items"]}
    live = [x for x in PB.SEED if PB.status_of(x[0], PB.code_of(x[0], x[2])) == "approved"]
    assert len(codes) == len(live) and r["gstInclusive"] and r["minDirect"] == 1000
    assert codes["jobs.individual_job_posting"]["price"] == 500
    assert codes["verification.company_verification_review"]["price"] == 4900 and codes["verification.company_verification_review"]["refundable"]
    assert not any(c.split(".")[0] in PB.HISTORICAL for c in codes)  # §12 historical lines never sold
    assert codes["leads.valid_lead_response"]["price"] == 100 and codes["company_jobs.bulk_recruitment_campaign_setup"]["price"] == 900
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


def test_every_live_price_in_approved_range_and_tagged(client):
    for i in client.get("/pricing").json()["items"]:
        if i["code"] in PB.OWNER_APPROVED: assert i["price"] == PB.OWNER_APPROVED[i["code"]], i["code"]; continue
        lo, hi = PB.RANGE[i["feeType"]]
        assert lo <= i["price"] <= hi, i["code"]
        assert all(i.get(k) for k in ("payer", "beneficiary", "unit", "module", "channel", "taxClass", "refundPolicy", "entitlement", "feeType", "status"))
        assert i["status"] == "approved"


def test_historical_and_out_of_range_refused(client, admin):
    assert client.put("/admin/prices/lead_packs.10_valid_leads", json={"active": True}, headers=admin).status_code == 409
    assert client.put("/admin/prices/installs.target_10_installations", json={"active": True}, headers=admin).status_code == 409
    assert client.put("/admin/prices/jobs.individual_job_posting", json={"price": 1900}, headers=admin).status_code == 409
    assert client.put("/admin/prices/credit_packs.mini_package", json={"price": 200000}, headers=admin).status_code == 409
    assert client.put("/admin/prices/verification.company_verification_review", json={"price": 29900}, headers=admin).status_code == 409


def test_old_book_reconciled_forward_only(client):
    db = SessionLocal(); PB.ensure(db)
    i = db.get(PB.PriceItem, "installs.target_100_installations"); i.active = True
    j = db.get(PB.PriceItem, "company_jobs.it_job_posting"); j.price = 1900; db.commit()
    v0 = db.scalar(PB.select(PB.func.max(PB.PriceBookVersion.version)))
    v = PB.ensure(db); db.commit()
    assert v == v0 + 1 and not db.get(PB.PriceItem, "installs.target_100_installations").active
    assert db.get(PB.PriceItem, "company_jobs.it_job_posting").price == 900
    assert PB.ensure(db) == v  # idempotent
    db.close()


def test_ad_rate_card_proposed_off_and_one_cpl():
    ads = [x for x in PB.SEED if x[0] == "ads"]
    assert len(ads) == 19 and PB.status_of("ads") == "proposed"  # 9 Glow rate card + 4 Hush placements + 3 fee/agency + 3 setup services
    assert not any("lead" in n.lower() for _, _, n, *_ in ads) and PB.ADS_CPL == "leads.valid_lead_response"


def test_glow_rate_card_owner_approved_exact(client, admin):
    live = {i["code"]: i for i in client.get("/pricing").json()["items"]}
    assert all(c in live and live[c]["price"] == v for c, v in PB.OWNER_APPROVED.items())   # owner approval 28 Nov
    assert live["ads.cpc_per_valid_click"]["status"] == "approved"
    assert client.put("/admin/prices/ads.cpc_per_valid_click", json={"price": 300}, headers=admin).status_code == 409  # amount locked
    assert client.put("/admin/prices/ads.cpc_per_valid_click", json={"slab": {"type": "per_unit", "unit": 200}}, headers=admin).status_code == 409
    for c in (*PB.HUSH_PLACEMENT_SKU.values(), "ads.campaign_platform_fee", "ads.agency_seat_setup"):
        assert c not in live
        assert client.put(f"/admin/prices/{c}", json={"active": True}, headers=admin).status_code == 409


def test_graduated_slab_simulator(client, admin, riya):
    tiers = [{"from": 1, "to": 10, "unit": 500}, {"from": 11, "to": 50, "unit": 400}, {"from": 51, "unit": 300}]
    r = client.post("/admin/prices/simulate", json={"tiers": tiers, "qty": 60}, headers=admin).json()
    assert r["total"] == 24000 and [l["qty"] for l in r["lines"]] == [10, 40, 10]
    assert client.post("/admin/prices/simulate", json={"tiers": [{"from": 1, "to": 10, "unit": 500}, {"from": 12, "unit": 400}], "qty": 5}, headers=admin).status_code == 400
    assert client.post("/admin/prices/simulate", json={"tiers": tiers, "qty": 60}, headers=riya).status_code == 403


def test_percentage_fees_default_off():
    from app import routes_money as RM, config_resolver as R, config as C
    assert RM.DEFAULT_SETTINGS["feePercent"] == 0 and R.BASE["fees"]["platformFee"] == 0 and C.PLATFORM_FEE == 0


def test_staff_cannot_publish_own_drafts(client, admin):
    from tests.test_admin_roles import as_role
    h = as_role(client, "finance_approver")
    assert client.put("/admin/prices/jobs.freelance_requirement_posting", json={"price": 600}, headers=h).status_code == 200
    r = client.post("/admin/prices/publish", json={"note": "self"}, headers=h)
    assert r.status_code == 409 and "Someone else" in r.json()["detail"]
    client.delete("/admin/prices/jobs.freelance_requirement_posting/draft", headers=admin)


def test_user_price_ranges(client, admin, riya):
    from fastapi import HTTPException
    import pytest
    db = SessionLocal()
    with pytest.raises(HTTPException) as e: PB.check_range(db, "pro.consultation", 60000)
    assert e.value.status_code == 409  # fail closed until set
    db.close()
    assert client.put("/admin/prices/ranges/pro.consultation", json={"min": 50000, "max": 100000}, headers=riya).status_code == 403
    assert client.put("/admin/prices/ranges/pro.consultation", json={"min": 200000, "max": 100000}, headers=admin).status_code == 400
    assert client.put("/admin/prices/ranges/pro.consultation", json={"min": 50000, "max": 100000, "note": "owner example"}, headers=admin).json()["max"] == 100000
    db = SessionLocal()
    PB.check_range(db, "pro.consultation", 75000)
    for bad in (49999, 100001):
        with pytest.raises(HTTPException) as e: PB.check_range(db, "pro.consultation", bad)
        assert e.value.status_code == 400
    db.close()
    assert client.get("/pricing/ranges").json()["ranges"]["pro.consultation"] == {"min": 50000, "max": 100000}


def test_hush_placement_prices_off():
    names = [PB.code_of(s, n) for s, _, n, *_ in PB.SEED if s == "ads"]
    assert set(PB.HUSH_PLACEMENT_SKU.values()) <= set(names) and PB.status_of("ads") == "proposed"


def test_orders_are_inr_only(client, riya):
    import pytest
    from fastapi import HTTPException
    from app import routes_money as RM
    db = SessionLocal(); u = db.get(M.User, "usr_riya")
    try:
        for cur, amt in (("USD", 500), ("inr ", 500), ("INR", 0), ("INR", 10.5)):
            with pytest.raises(HTTPException) as e: RM.create_order(db, u, kind="service", ref_id="x", creator_id=None, amount=amt, currency=cur, provider="razorpay", description="t")
            assert e.value.status_code == 400
    finally:
        db.rollback(); db.close()


def test_location_time_rules(client, admin, riya):
    code = "jobs.part_time_job_posting"
    db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "state": "TN"}; db.commit(); db.close()
    base = client.post("/pricing/quote", headers=riya, json={"items": [{"code": code, "qty": 2}]}).json()["total"]
    assert client.post(f"/admin/prices/{code}/rules", json={"price": 1500}, headers=admin).status_code == 400   # note required
    big = client.post(f"/admin/prices/{code}/rules", json={"price": 150000, "note": "owner: any amount"}, headers=admin)
    assert big.status_code == 200                                                 # owner 29 Nov: amounts not range-limited
    client.delete(f"/admin/prices/{code}/rules/{big.json()['id']}", headers=admin)
    assert client.post("/admin/prices/installs.target_10_installations/rules", json={"price": 100, "note": "x y z"}, headers=admin).status_code == 409  # off price
    assert client.post("/admin/prices/ads.cpc_per_valid_click/rules", json={"price": 300, "note": "TN promo"}, headers=admin).status_code == 200
    assert client.post(f"/admin/prices/{code}/rules", json={"price": 300, "states": ["TN"], "zones": ["IN-SOUTH"], "note": "both"}, headers=admin).status_code == 400
    assert client.post(f"/admin/prices/{code}/rules", json={"price": 300, "note": "nope"}, headers=riya).status_code == 403
    for r in client.get("/admin/prices/ads.cpc_per_valid_click/rules", headers=admin).json(): client.delete(f"/admin/prices/ads.cpc_per_valid_click/rules/{r['id']}", headers=admin)
    allin = client.post(f"/admin/prices/{code}/rules", json={"price": 400, "note": "all India"}, headers=admin).json()
    tn = client.post(f"/admin/prices/{code}/rules", json={"price": 300, "states": ["TN"], "note": "TN launch"}, headers=admin).json()
    later = client.post(f"/admin/prices/{code}/rules", json={"price": 200, "states": ["TN"], "startAt": M.now_ms() + 86_400_000, "note": "tomorrow"}, headers=admin).json()
    q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": code, "qty": 2}]}).json()
    assert q["total"] == 600 and q["lines"][0]["rule"]["id"] == tn["id"]           # state beats all-India; future rule ignored
    assert client.delete(f"/admin/prices/{code}/rules/{tn['id']}", headers=admin).status_code == 200
    assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": code, "qty": 2}]}).json()["total"] == 800   # instantly
    db = SessionLocal(); stored = db.get(PB.ServiceQuote, q["id"]); assert stored.total == 600; db.close()   # accepted quote frozen
    for r in (allin, later): client.delete(f"/admin/prices/{code}/rules/{r['id']}", headers=admin)
    assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": code, "qty": 2}]}).json()["total"] == base


# ---- 29 Nov review (vibeloop1, vibeloop5) ----
CODE = "jobs.part_time_job_posting"
def _clear(client, admin, code=CODE):
    for r in client.get(f"/admin/prices/{code}/rules", headers=admin).json(): client.delete(f"/admin/prices/{code}/rules/{r['id']}", headers=admin)

def test_state_rule_matches_a_state_set_in_the_app(client, admin, riya):
    db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.profile = {k: v for k, v in (u.profile or {}).items() if k != "state"}; db.commit(); db.close()
    assert client.patch("/me/profile", json={"state": "TN"}, headers=riya).status_code == 200            # the real route, not the column
    client.post(f"/admin/prices/{CODE}/rules", json={"price": 300, "states": ["TN"], "note": "TN only"}, headers=admin)
    try: assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": CODE}]}).json()["total"] == 300
    finally: _clear(client, admin)

def test_shown_price_is_the_charged_price(client, admin, riya):
    client.patch("/me/profile", json={"state": "TN"}, headers=riya)
    client.post(f"/admin/prices/{CODE}/rules", json={"price": 300, "states": ["TN"], "note": "TN only"}, headers=admin)
    try:
        show = lambda **k: next(i for i in client.get("/pricing", **k).json()["items"] if i["code"] == CODE)
        assert show(headers=riya)["price"] == client.post("/pricing/quote", headers=riya, json={"items": [{"code": CODE}]}).json()["total"] == 300
        anon = show(); assert anon["price"] == 500 and anon["priceVaries"] is True
    finally: _clear(client, admin)
    assert show()["priceVaries"] is False

def test_admin_list_says_why_a_line_cannot_be_live(client, admin):
    it = {i["code"]: i for i in client.get("/admin/prices", headers=admin).json()["items"]}
    assert it["ads.cpc_per_valid_click"]["canBeLive"] and it[CODE]["whyNot"] is None
    assert not it["ads.hush_inbox_placement_rate"]["canBeLive"] and "proposed" in it["ads.hush_inbox_placement_rate"]["whyNot"]
