"""HGV2-07 price book: Appendix B seeded active, drafts → publish → versions → rollback, server quote, confirm step, receipts."""
import pytest
from app.db import SessionLocal
from app import models as M
from app import price_book as PB
pytestmark = pytest.mark.usefixtures("dated")   # adult-only gates ask a known age; the seed has none on purpose


@pytest.fixture(autouse=True)
def _book_seeded(client):      # after `client`: it creates the tables
    """The book is seeded on its first read (PB.ensure); these tests also read price rows straight from the database, so it is seeded before each one (a fresh Postgres has none)."""
    with SessionLocal() as db: PB.ensure(db); db.commit()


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
    live = [x for x in PB.SEED if PB.status_of(x[0], PB.code_of(x[0], x[2])) == "approved" and x[0] not in ("magic", "join", "sites")]   # Magic Edit, the joining fee and LoopVib Sites downloads have no price yet, so they are off
    assert len(every) == len(PB.SEED) and len(codes) == len(live) and r["gstInclusive"] and r["minDirect"] == 1000
    # only the approved amounts are live (owner spec 28 Nov, develop's tests/test_pricing_policy.py); the rest exist as disabled sandbox SKUs
    assert set(codes) == {c for c, i in every.items() if i["active"]} and set(codes) < set(every)
    assert codes["jobs.individual_job_posting"]["price"] == 500
    assert codes["verification.company_verification_review"]["price"] == 4900 and codes["verification.company_verification_review"]["refundable"]
    assert every["company_installs.target_1000000_installations"]["price"] == 999900 and not every["company_installs.target_1000000_installations"]["active"]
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
    assert r["sandbox"] and r["testMode"]      # the person's own order view no longer names the gateway (vibeloop5 8cd1d4e0, CHANGED_EXPECTATIONS)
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


def second(client, r, role="finance_approver"):
    """Someone else approves the request `r` got; returns what the change itself returned."""
    from tests.test_admin_roles import as_role
    assert r.status_code == 202, r.text
    x = client.post(f"/admin/prices/rule-requests/{r.json()['request']['id']}/approve", headers=as_role(client, role)).json()
    assert x["status"] == "executed", x
    return x["result"]


def test_drafts_publish_versions_rollback(client, riya, admin, sandbox):
    code = "jobs.individual_job_posting"
    assert client.put(f"/admin/prices/{code}", headers=riya, json={"price": 700}).status_code == 403
    assert client.put(f"/admin/prices/{code}", headers=admin, json={"price": 50}).status_code == 422  # below ₹1
    q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": "credit_packs.basic_package"}]}).json()
    d = client.put(f"/admin/prices/{code}", headers=admin, json={"price": 700}).json()
    assert d["draft"] == {"price": 700} and d["price"] == 500
    assert client.get("/pricing?section=jobs").json()["items"][0]["price"] == 500  # draft isn't live
    client.put("/admin/prices/jobs.part_time_job_posting", headers=admin, json={"active": False})
    p = second(client, client.post("/admin/prices/publish", headers=admin, json={"note": "launch tweak"}))
    assert p["version"] == 2 and set(p["published"]) == {code, "jobs.part_time_job_posting"}
    live = {i["code"]: i for i in client.get("/pricing").json()["items"]}
    assert live[code]["price"] == 700 and "jobs.part_time_job_posting" not in live
    assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": "jobs.part_time_job_posting"}]}).status_code == 400
    assert "changed" in client.post(f"/pricing/quotes/{q['id']}/confirm", headers=riya, json={}).json()["detail"]  # old book
    assert client.post("/admin/prices/publish", headers=admin, json={}).status_code == 409
    rb = second(client, client.post("/admin/prices/rollback", headers=admin, json={"version": 1}))
    assert rb["version"] == 3
    live = {i["code"]: i for i in client.get("/pricing").json()["items"]}
    assert live[code]["price"] == 500 and "jobs.part_time_job_posting" in live
    assert [v["version"] for v in client.get("/admin/prices/versions", headers=admin).json()] == [3, 2, 1]
    db = SessionLocal()
    assert db.query(M.Audit).filter(M.Audit.action.in_(("price.publish", "price.rollback", "price.draft"))).count() >= 4
    db.close()


def test_drop_draft(client, admin):
    client.put("/admin/prices/leads.lead_report_export", headers=admin, json={"price": 900})
    gone = client.delete("/admin/prices/leads.lead_report_export/draft", headers=admin)
    assert gone.json()["draft"] is None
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
    assert r.status_code == 202   # asking is allowed; approving your own request is not, and nothing is live
    assert client.post(f"/admin/prices/rule-requests/{r.json()['request']['id']}/approve", headers=h).status_code == 403
    assert {i["code"]: i["price"] for i in client.get("/admin/prices", headers=admin).json()["items"]}["jobs.freelance_requirement_posting"] != 600
    client.post(f"/admin/prices/rule-requests/{r.json()['request']['id']}/cancel", headers=h)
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
    assert second(client, client.put("/admin/prices/ranges/pro.consultation", json={"min": 50000, "max": 100000, "note": "owner example"}, headers=admin))["max"] == 100000      # L888: a second person, always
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


def _second(client):
    from tests.test_admin_roles import as_role
    return as_role(client, "finance_approver")

def _add(client, admin, code, body):
    """Ask as admin, approve as a different finance approver; returns the live rule."""
    r = client.post(f"/admin/prices/{code}/rules", json=body, headers=admin); assert r.status_code == 202, r.text
    a = client.post(f"/admin/prices/rule-requests/{r.json()['request']['id']}/approve", headers=_second(client), json={}).json()
    assert a["status"] == "executed", a; return a["result"]

def _del(client, admin, code, rid):
    r = client.delete(f"/admin/prices/{code}/rules/{rid}", headers=admin); assert r.status_code == 202, r.text
    assert client.post(f"/admin/prices/rule-requests/{r.json()['request']['id']}/approve", headers=_second(client), json={}).json()["status"] == "executed"


def test_location_time_rules(client, admin, riya):
    code = "jobs.part_time_job_posting"
    db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "state": "TN"}; db.commit(); db.close()
    base = client.post("/pricing/quote", headers=riya, json={"items": [{"code": code, "qty": 2}]}).json()["total"]
    assert client.post(f"/admin/prices/{code}/rules", json={"price": 1500}, headers=admin).status_code == 400   # note required
    big = _add(client, admin, code, {"price": 150000, "note": "owner: any amount"})
    assert big["price"] == 150000                                                 # owner 29 Nov: amounts not range-limited
    _del(client, admin, code, big["id"])
    assert client.post("/admin/prices/installs.target_10_installations/rules", json={"price": 100, "note": "x y z"}, headers=admin).status_code == 409  # off price
    assert client.post("/admin/prices/ads.cpc_per_valid_click/rules", json={"price": 300, "note": "TN promo"}, headers=admin).status_code == 202
    assert client.post(f"/admin/prices/{code}/rules", json={"price": 300, "states": ["TN"], "zones": ["IN-SOUTH"], "note": "both"}, headers=admin).status_code == 400
    assert client.post(f"/admin/prices/{code}/rules", json={"price": 300, "note": "nope"}, headers=riya).status_code == 403
    allin = _add(client, admin, code, {"price": 400, "note": "all India"})
    tn = _add(client, admin, code, {"price": 300, "states": ["TN"], "note": "TN launch"})
    later = _add(client, admin, code, {"price": 200, "states": ["TN"], "startAt": M.now_ms() + 86_400_000, "note": "tomorrow"})
    q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": code, "qty": 2}]}).json()
    assert q["total"] == 600 and q["lines"][0]["rule"]["id"] == tn["id"]           # state beats all-India; future rule ignored
    _del(client, admin, code, tn["id"])
    assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": code, "qty": 2}]}).json()["total"] == 800   # instantly
    db = SessionLocal(); stored = db.get(PB.ServiceQuote, q["id"]); assert stored.total == 600; db.close()   # accepted quote frozen
    for r in (allin, later): _del(client, admin, code, r["id"])
    assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": code, "qty": 2}]}).json()["total"] == base


# ---- 29 Nov review (vibeloop1, vibeloop5) ----
CODE = "jobs.part_time_job_posting"
def _clear(client, admin, code=CODE):
    for r in client.get(f"/admin/prices/{code}/rules", headers=admin).json(): _del(client, admin, code, r["id"])

def test_state_rule_matches_a_state_set_in_the_app(client, admin, riya):
    db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.profile = {k: v for k, v in (u.profile or {}).items() if k != "state"}; db.commit(); db.close()
    assert client.patch("/me/profile", json={"state": "TN"}, headers=riya).status_code == 200            # the real route, not the column
    _add(client, admin, CODE, {"price": 300, "states": ["TN"], "note": "TN only"})
    try: assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": CODE}]}).json()["total"] == 300
    finally: _clear(client, admin)

def test_shown_price_is_the_charged_price(client, admin, riya):
    client.patch("/me/profile", json={"state": "TN"}, headers=riya)
    _add(client, admin, CODE, {"price": 300, "states": ["TN"], "note": "TN only"})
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

def test_rules_always_need_a_second_person(client, admin):
    from tests.test_admin_roles import as_role
    assert client.get("/admin/approvals/settings", headers=admin).json()["enabled"] is False      # the switch is OFF
    ask = lambda: client.post(f"/admin/prices/{CODE}/rules", json={"price": 300, "note": "why not"}, headers=admin)
    live = lambda: client.get(f"/admin/prices/{CODE}/rules", headers=admin).json()
    r = ask(); rid = r.json()["request"]["id"]; url = f"/admin/prices/rule-requests/{rid}/approve"
    assert r.status_code == 202 and live() == []                                                               # nothing changed yet
    assert client.post(url, headers=admin, json={}).status_code == 403 and live() == []                        # owner can't approve their own
    x = client.post(url, headers=as_role(client, "finance_viewer"), json={}); assert x.status_code == 403 and live() == []
    assert client.post(url, headers=_second(client), json={}).json()["status"] == "executed" and len(live()) == 1
    k = live()[0]["id"]; d = client.delete(f"/admin/prices/{CODE}/rules/{k}", headers=admin)
    assert d.status_code == 202 and len(live()) == 1                                                           # still live until approved
    no = client.post(f"/admin/prices/rule-requests/{d.json()['request']['id']}/reject", headers=_second(client), json={"note": "keep it"})
    assert no.status_code == 200 and len(live()) == 1
    _del(client, admin, CODE, k); assert live() == []

def _ask(client, h, price=300): return client.post(f"/admin/prices/{CODE}/rules", json={"price": price, "note": "why not"}, headers=h).json()["request"]["id"]
def _live(client, admin): return client.get(f"/admin/prices/{CODE}/rules", headers=admin).json()
def _ok(client, rid): return client.post(f"/admin/prices/rule-requests/{rid}/approve", headers=_second(client), json={})

def test_general_approvals_page_cannot_skip_pricing_approval(client, admin, monkeypatch):
    from app import perms
    from tests.test_admin_roles import as_role
    rid = _ask(client, admin); h = as_role(client, "finance_admin"); real = perms.user_perms
    monkeypatch.setattr(perms, "user_perms", lambda db, u: set(real(db, u)) - {"pricing.approve"})
    out = client.post(f"/admin/approvals/requests/{rid}/approve", headers=h, json={})
    assert out.json()["status"] == "failed" and _live(client, admin) == []

def test_rule_request_is_visible_cancellable_and_expires(client, admin):
    from app import makerchecker as MC
    rid = _ask(client, admin); row = lambda h: next(x for x in client.get("/admin/prices/rule-requests", headers=h).json() if x["id"] == rid)
    assert row(admin)["mine"] and not row(admin)["canApprove"] and row(_second(client))["canApprove"] and row(admin)["expiresAt"] > M.now_ms()
    assert client.post(f"/admin/prices/rule-requests/{rid}/cancel", headers=_second(client)).status_code == 403
    assert client.post(f"/admin/prices/rule-requests/{rid}/cancel", headers=admin).status_code == 200
    assert _ok(client, rid).status_code == 409 and _live(client, admin) == []
    old = _ask(client, admin); db = SessionLocal(); db.get(MC.ApprovalRequest, old).at = 1; db.commit(); db.close()
    assert _ok(client, old).status_code == 409 and _live(client, admin) == []

@pytest.mark.parametrize("change", ["price", "active", "rules"])
def test_approval_fails_if_the_price_changed_meanwhile(client, admin, change):
    rid = _ask(client, admin); db = SessionLocal(); i = db.get(PB.PriceItem, CODE); was = (i.price, i.active)
    if change == "price": i.price = 400
    elif change == "active": i.active = False
    else: db.add(M.KV(ns="priceRules", key=CODE, value=[{"id": "z", "price": 100, "states": [], "zones": [], "startAt": None, "endAt": None, "note": "z", "at": 1}]))
    db.commit(); db.close()
    try: assert _ok(client, rid).json()["status"] == "failed" and "Ask again" in str(_ok_result(client, admin, rid))
    finally:
        db = SessionLocal(); i = db.get(PB.PriceItem, CODE); i.price, i.active = was; k = db.get(M.KV, ("priceRules", CODE))
        if k: db.delete(k)
        db.commit(); db.close()
def _ok_result(client, admin, rid): return next(x for x in client.get("/admin/approvals/requests?status=failed", headers=admin).json() if x["id"] == rid)["result"]

def test_same_request_cannot_run_twice_and_audit_names_both(client, admin):
    rid = _ask(client, admin); assert _ok(client, rid).json()["status"] == "executed" and _ok(client, rid).status_code == 409 and len(_live(client, admin)) == 1
    db = SessionLocal(); d = [x.detail for x in db.scalars(PB.select(M.Audit).where(M.Audit.action == "approval.executed")) if rid in x.detail]; db.close()
    assert len(d) == 1 and "requested by" in d[0]; _clear(client, admin)

def test_with_nobody_else_able_to_approve_it_waits(client, admin):
    rid = _ask(client, admin)
    for path in (f"/admin/prices/rule-requests/{rid}/approve", f"/admin/approvals/requests/{rid}/approve"):
        assert client.post(path, headers=admin, json={}).status_code == 403
    assert _live(client, admin) == [] and any(x["id"] == rid for x in client.get("/admin/prices/rule-requests", headers=admin).json())
    client.post(f"/admin/prices/rule-requests/{rid}/cancel", headers=admin)

def test_there_is_no_way_to_edit_or_replace_a_rule(client, admin):
    w = sorted((m, r.path) for r in PB.router.routes if "/rules" in getattr(r, "path", "") and "/admin/prices" in r.path for m in r.methods if m not in ("GET", "HEAD"))
    assert w == [("DELETE", "/admin/prices/{code}/rules/{rid}"), ("POST", "/admin/prices/{code}/rules")]
    assert client.put(f"/admin/prices/{CODE}", json={"rules": [{"price": 1}]}, headers=admin).status_code in (400, 422) and _live(client, admin) == []


def test_a_lost_line_comes_back_off_as_a_new_version(client):
    """A book that has versions but lost a seeded line (vibeloop5's case): ensure() brings it back OFF, never on, and says so in a new version."""
    code = "leads.lead_report_export"
    with SessionLocal() as db:
        PB.ensure(db); db.commit(); was = db.get(PB.PriceItem, code).active; db.delete(db.get(PB.PriceItem, code)); db.commit()
        v0 = db.scalar(PB.select(PB.func.max(PB.PriceBookVersion.version)))
        v = PB.ensure(db); db.commit(); i = db.get(PB.PriceItem, code)
        assert i is not None and i.active is False and v == v0 + 1 and "missing lines added, off" in db.get(PB.PriceBookVersion, v).note
        assert PB.ensure(db) == v      # nothing more to add
        i.active = was; db.commit()      # later tests see the line as it was


def test_two_requests_filling_a_lost_line_write_it_once(client):
    """vibeloop5 M1: two requests at once on a book missing a line: exactly one new version, the line once, no error (Postgres lock)."""
    import threading
    code = "leads.lead_report_export"
    with SessionLocal() as db:
        if db.get_bind().dialect.name != "postgresql": pytest.skip("the lock is Postgres's; SQLite runs one writer at a time")
        PB.ensure(db); db.commit(); was = db.get(PB.PriceItem, code).active; db.delete(db.get(PB.PriceItem, code)); db.commit()
        v0 = db.scalar(PB.select(PB.func.max(PB.PriceBookVersion.version)))
    out, bar = [], threading.Barrier(2)
    def one():
        with SessionLocal() as s:
            try: bar.wait(10); out.append(PB.ensure(s)); s.commit()
            except Exception as e: out.append(repr(e))
    ts = [threading.Thread(target=one) for _ in range(2)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    with SessionLocal() as db:
        assert out == [v0 + 1, v0 + 1], out
        assert db.scalar(PB.select(PB.func.max(PB.PriceBookVersion.version))) == v0 + 1
        assert db.query(PB.PriceItem).filter_by(code=code).count() == 1
        db.get(PB.PriceItem, code).active = was; db.commit()


def test_an_unknown_code_is_a_plain_404_and_writes_nothing(client, admin):
    """vibeloop5 L1: only a code the book should have makes a read look for missing lines."""
    with SessionLocal() as db: PB.ensure(db); db.commit(); v0 = db.scalar(PB.select(PB.func.max(PB.PriceBookVersion.version)))
    assert client.get("/admin/prices/no.such_code/rules", headers=admin).status_code == 404
    with SessionLocal() as db: assert db.scalar(PB.select(PB.func.max(PB.PriceBookVersion.version))) == v0


def test_a_complete_book_never_makes_buyers_wait(client):
    """vibeloop5 M2: with nothing to repair, ensure() takes no lock: one request holding its transaction open after ensure()
    (as a checkout does while it calls the gateway) does not hold up another's ensure()."""
    import threading, time
    with SessionLocal() as db:
        if db.get_bind().dialect.name != "postgresql": pytest.skip("the lock is Postgres's")
        PB.ensure(db); db.commit()
    held, release, took = threading.Event(), threading.Event(), []
    def slow():
        with SessionLocal() as s: PB.ensure(s); held.set(); release.wait(10); s.rollback()
    t = threading.Thread(target=slow); t.start(); assert held.wait(10)
    try:
        with SessionLocal() as s: t0 = time.monotonic(); PB.ensure(s); took.append(time.monotonic() - t0)
    finally: release.set(); t.join(15)
    assert took and took[0] < 1.0, took
