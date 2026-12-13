"""Agreed prices need two people and reach only their company; one payment is split to the paisa and credited once, in test mode only; a deal needs two people and never passes its limit."""
import pytest
from sqlalchemy import select
from app import models as M, models_ads as A, enterprise_money as EM
from app.db import SessionLocal
from app.enterprise_models import EntPrice
from app.routes_advertisers import wallet
from tests.test_enterprise import brand, member, on as _on      # noqa: F401
from tests.test_enterprise_budgets import campaign, co, limits, spend      # noqa: F401
from tests.test_enterprise_campaigns import branch, camp, made, plan, scoped      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated"); on = _on
DAY = 86_400_000

@pytest.fixture
def biz(client, admin, co, monkeypatch):
    from app.config_resolver import BASE
    from app.enterprise_models import EntCompany
    for k in ("entPayments", "entDeals", "entSlabs", "money"): monkeypatch.setitem(BASE["features"], k, True)
    with SessionLocal() as db: x = db.get(EntCompany, co); x.features = {**x.features, "payments": True, "deals": True}; db.get(A.Advertiser, co).status = "verified"; db.commit()
    limits(client, admin, co, monthlySpend=50_000_000, approvalAbove=50_000_000); return co

def price(**k):
    with SessionLocal() as db: p = EntPrice(**{"charge": "view", "model": {"type": "per_unit", "unit": 9000}, "on": True, **k}); db.add(p); db.commit(); return p.id

def rate(cid, b=""):
    i = campaign(cid, b)
    with SessionLocal() as db: return EM.cpm(db, db.get(A.Campaign, i))


def test_the_closest_price_holds_and_only_while_it_is_on(client, biz, monkeypatch):
    from app.config_resolver import BASE
    x, y = brand(biz, "Aa Foods"), brand(biz, "Bb Foods"); assert rate(biz, x) is None
    price(); price(company_id=biz, model={"type": "per_unit", "unit": 8000}); price(company_id=biz, brand_id=x, model={"type": "per_unit", "unit": 7000}); price(company_id=biz, brand_id=x, on=False, model={"type": "per_unit", "unit": 100}); price(company_id="other", model={"type": "per_unit", "unit": 1000})
    assert rate(biz, x) == 7000 and rate(biz, y) == 8000
    price(company_id=biz, brand_id=y, end_at=1, model={"type": "per_unit", "unit": 500}); assert rate(biz, y) == 8000      # its time is over
    price(company_id=biz, brand_id=y, model={"type": "volume", "tiers": [{"from": 1, "to": 99, "unit": 9000}, {"from": 100, "unit": 6000}]}); assert rate(biz, y) == 6000      # ₹10,000 buys more than 100 thousand views
    monkeypatch.setitem(BASE["features"], "entSlabs", False); assert rate(biz, x) is None and client.get("/ent/prices").status_code in (401, 404)


def test_a_price_takes_a_second_person(client, admin, riya, biz):
    b = {"companyId": biz, "charge": "view", "model": {"type": "per_unit", "unit": 9000}, "on": True, "reason": "contract"}
    r = client.post("/admin/ent/prices", json=b, headers=admin); assert r.status_code == 202 and r.json()["approvalRequired"]
    assert client.get("/admin/ent/prices", headers=admin).json()["items"] == [] and client.get("/admin/ent/prices", headers=riya).status_code == 403
    for bad in ({"model": {"type": "per_unit", "unit": 5}}, {"model": {"type": "flat", "amount": 900}}, {"model": {}}, {"brandId": "nope"}, {"startAt": 5, "endAt": 4}): assert client.post("/admin/ent/prices", json={**b, **bad}, headers=admin).status_code == 400, bad


def test_one_payment_for_all_brands(client, admin, riya, biz, monkeypatch):
    from app import sandbox
    monkeypatch.setattr(sandbox, "enabled", lambda: True); x, y = brand(biz, "Aa Foods"), brand(biz, "Bb Foods"); b = {"split": {x: 60_000, y: 40_001}, "po": "PO-7", "idem": "pay-00001"}
    r = client.post("/ent/payments", json=b, headers=riya); assert r.status_code == 200, r.text
    p = r.json(); assert p["total"] == 100_001 and p["status"] == "ready" and p["testMode"] and client.post("/ent/payments", json=b, headers=riya).json()["id"] == p["id"]
    assert client.post("/ent/payments", json={**b, "split": {x: 70_000}}, headers=riya).status_code == 409 and client.post("/ent/payments", json={"split": {"brd_other": 60_000}, "idem": "pay-00002"}, headers=riya).status_code == 404
    with SessionLocal() as db: before = wallet(db, biz)
    o = client.post(f"/ent/payments/{p['id']}/pay", headers=riya); assert o.status_code == 200, o.text
    o = o.json(); assert o["status"] == "paying" and o["payUrl"] and client.post(f"/ent/payments/{p['id']}/pay", headers=riya).json()["orderId"] == o["orderId"]
    with SessionLocal() as db: k = db.get(M.Order, o["orderId"]); assert (k.kind, k.ref_id, k.amount, k.test_mode) == ("ad_topup", biz, 100_001, True) and wallet(db, biz) == before
    from app import routes_money as RM
    monkeypatch.setattr(RM, "get_config", lambda db, p: {"mode": "live"}); assert client.post(f"/ent/payments/{p['id']}/pay", headers=riya).status_code == 403


def test_a_large_payment_waits_and_a_withdrawn_one_cannot_be_paid(client, admin, riya, biz):
    limits(client, admin, biz, approvalAbove=0); x = brand(biz, "Aa Foods"); h, _ = member(client, riya, "u3@demo.vibeloop.app", "admin")
    def ask(i): return client.post("/ent/payments", json={"split": {x: 60_000}, "idem": f"pay-0000{i}"}, headers=riya).json()
    def req(p): return next(a["id"] for a in client.get("/ent/approvals", headers=riya).json()["items"] if a["ref"] == p["id"])
    p = ask(1); assert p["status"] == "waiting" and client.post(f"/ent/payments/{p['id']}/pay", headers=riya).status_code == 409
    assert client.post(f"/ent/approvals/{req(p)}", json={"approve": True}, headers=riya).status_code == 403 and client.post(f"/ent/approvals/{req(p)}", json={"approve": True}, headers=h).json()["status"] == "approved"
    q = ask(2); client.post(f"/ent/approvals/{req(q)}/withdraw", headers=riya); s = {i["id"]: i["status"] for i in client.get("/ent/payments", headers=riya).json()["items"]}; assert s == {p["id"]: "ready", q["id"]: "refused"}


def test_the_bill_says_whose_spend_it_is(client, admin, riya, biz):
    x, y = brand(biz, "Aa Foods"), brand(biz, "Bb Foods"); assert spend(biz, "1", 300, campaign(biz, x)) and spend(biz, "2", 500, campaign(biz, y)) and spend(biz, "3", 7, campaign(biz))
    import datetime as dt
    m = dt.datetime.fromtimestamp((M.now_ms() + 19_800_000) / 1000, dt.timezone.utc).strftime("%Y-%m"); r = client.get(f"/ent/invoices/{m}", headers=riya).json()
    assert r["spend"] == 807 and {i["brand"]: i["spend"] for i in r["byBrand"]} == {"Aa Foods": 300, "Bb Foods": 500, "No brand": 7} and client.get("/ent/invoices/2026-13", headers=riya).status_code == 400
    h, uid = member(client, riya, "u3@demo.vibeloop.app", "billing_manager"); scoped(biz, uid, brand_ids=[x])
    for p in (f"invoices/{m}", "payments", "prices"): assert client.get(f"/ent/{p}", headers=h).status_code == 403, p


def test_a_deal_takes_two_people_and_stops_at_its_limit(client, riya, biz):
    x, y = brand(biz, "Aa Foods"), brand(biz, "Bb Foods"); branch(biz, x, "N1", "North", city="Chennai"); n = M.now_ms(); h, _ = member(client, riya, "u3@demo.vibeloop.app", "admin")
    b = {"title": "Free chai", "text": "With any meal", "scope": {"all": False, "brandIds": [], "branchIds": [], "zones": ["North"]}, "startAt": n - 1000, "endAt": n + DAY, "cap": 2}
    d = client.post("/ent/deals", json=b, headers=riya); assert d.status_code == 200, d.text
    d = d.json(); assert d["status"] == "waiting" and client.get(f"/brands/{x}/deals", headers=h).json()["items"] == [] and client.post(f"/ent/deals/{d['id']}/use", headers=riya).status_code == 409
    assert client.post(f"/ent/approvals/{d['approvalId']}", json={"approve": True}, headers=riya).status_code == 403; r = client.post(f"/ent/approvals/{d['approvalId']}", json={"approve": True}, headers=h); assert r.json()["status"] == "approved", r.text
    seen = client.get(f"/brands/{x}/deals", headers=h).json()["items"]; assert seen[0]["branches"] == [{"name": "Shop N1", "city": "Chennai"}] and client.get(f"/brands/{y}/deals", headers=h).json()["items"] == []
    assert [client.post(f"/ent/deals/{d['id']}/use", headers=riya).status_code for _ in range(3)] == [200, 200, 409] and client.get(f"/brands/{x}/deals", headers=h).json()["items"] == []


def test_money_is_written_the_way_people_read_it():
    from app.enterprise import rs
    assert [rs(p) for p in (None, 0, 50, 100_000, 10_000_000, 125_000_000_00, -150)] == ["no limit", "₹0", "₹0.50", "₹1,000", "₹1,00,000", "₹12,50,00,000", "-₹1.50"]

def test_an_ordinary_top_up_keeps_the_companys_second_person(client, admin, riya, biz, monkeypatch):
    from app.config_resolver import BASE
    from app import sandbox
    monkeypatch.setattr(sandbox, "enabled", lambda: True)      # the test payment page; without it there is no gateway (409)
    limits(client, admin, biz, approvalAbove=0); top = lambda: client.post("/business/wallet/topup", json={"amount": 60_000}, headers=riya)      # noqa: E731
    r = top(); assert r.status_code == 403 and "second person" in r.text, r.text
    limits(client, admin, biz, approvalAbove=100_000); assert top().status_code == 200; assert top().status_code == 403      # two together pass the limit
    monkeypatch.setitem(BASE["features"], "entPayments", False); assert top().status_code == 200

def test_a_smaller_budget_loses_a_volume_price_that_is_over(client, admin, riya, camp, monkeypatch):      # noqa: F811
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "entSlabs", True); monkeypatch.setitem(BASE["features"], "adsBudgetChange", True); b = brand(camp, "Aa Foods")
    with SessionLocal() as db: p = EntPrice(company_id=camp, charge="view", on=True, model={"type": "volume", "tiers": [{"from": 1, "to": 99, "unit": 9000}, {"from": 100, "unit": 200}]}); db.add(p); db.commit(); pid = p.id
    i = client.post("/ent/campaigns", json=plan(1_000_000, brandIds=[b]), headers=riya).json()["id"]; assert client.post(f"/ent/campaigns/{i}/send", headers=riya).status_code == 200
    k = made(camp)[0].id; assert client.post(f"/admin/campaigns/{k}/review", json={"action": "approve", "note": "ok"}, headers=admin).status_code == 200; assert made(camp)[0].cpm_rate == 200
    with SessionLocal() as db: db.get(EntPrice, pid).on = False; db.commit()
    r = client.put(f"/business/campaigns/{k}/budget", json={"budget": 100_000, "reason": "smaller please"}, headers=riya); assert r.status_code == 200, r.text
    assert made(camp)[0].cpm_rate > 200
