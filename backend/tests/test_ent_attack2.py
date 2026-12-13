"""Attacks on LoopVib for Enterprise parts 2 to 4: the second person, the budgets, the prices, a frozen company, and what a person with part of the company reaches."""
from concurrent.futures import ThreadPoolExecutor
import pytest
from sqlalchemy import select
from app import models as M, models_ads as A, routes_advertisers as RA
from app.db import SessionLocal
from app.enterprise_models import EntApproval, EntBudget, EntCompany, EntPrice
from app.routes_advertisers import wallet
from tests.test_enterprise import brand, member, on as _on      # noqa: F401
from tests.test_enterprise_budgets import budget, campaign, co, limits, row, spend      # noqa: F401
from tests.test_enterprise_campaigns import branch, camp, made, plan, scoped      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated"); on = _on

def together(fs):
    with ThreadPoolExecutor(len(fs)) as ex: return [f.result() for f in [ex.submit(x) for x in fs]]

def plain_body(b=500_000, **creative):
    n = M.now_ms(); return {"name": "By the side door", "type": "profile_promotion", "objective": "reach", "creative": {"headline": "Hi", **creative}, "budget": b, "startAt": n, "endAt": n + 7 * 86_400_000, "targeting": {}, "placements": ["feed"]}

def test_the_ordinary_campaign_route_does_not_skip_the_second_person(client, admin, riya, camp):      # noqa: F811
    limits(client, admin, camp, approvalAbove=0); brand(camp, "Aa Foods")
    r = client.post("/business/campaigns", json=plain_body(), headers=riya); print("create", r.status_code, r.text[:200])
    if r.status_code != 200: return
    s = client.post(f"/business/campaigns/{r.json()['id']}/submit", headers=riya); print("submit", s.status_code, s.text[:200])
    assert s.status_code != 200 and {c.status for c in made(camp)} == {"draft"}

def test_a_part_sent_back_for_changes_is_not_raised_alone(client, admin, riya, camp):      # noqa: F811
    limits(client, admin, camp, approvalAbove=0); b = brand(camp, "Aa Foods"); h, _ = member(client, riya, "u3@demo.vibeloop.app", "admin")
    i = client.post("/ent/campaigns", json=plan(100_000, brandIds=[b]), headers=riya).json()["id"]; s = client.post(f"/ent/campaigns/{i}/send", headers=riya).json()
    assert client.post(f"/ent/approvals/{s['approvalId']}", json={"approve": True}, headers=h).json()["status"] == "approved"
    k = made(camp)[0].id
    with SessionLocal() as db: db.get(A.Campaign, k).status = "changes"; db.commit()
    e = client.put(f"/business/campaigns/{k}", json=plain_body(900_000, brandId=b), headers=riya); print("edit", e.status_code, e.text[:200])
    s = client.post(f"/business/campaigns/{k}/submit", headers=riya); print("submit", s.status_code, s.text[:200])
    c = made(camp)[0]; assert not (c.status == "pending" and c.budget > 100_000)

def test_leaving_out_the_brand_does_not_leave_its_budget(client, admin, riya, camp):      # noqa: F811
    b = brand(camp, "Aa Foods"); budget(camp, "brand", b, total=0); r = client.post("/business/campaigns", json=plain_body(), headers=riya)
    if r.status_code != 200: return
    assert not spend(camp, "x1", 100, r.json()["id"])

def test_switched_off_means_an_old_request_sends_nothing(client, admin, riya, camp, monkeypatch):      # noqa: F811
    from app.config_resolver import BASE
    limits(client, admin, camp, approvalAbove=0); brand(camp, "Aa Foods"); h, _ = member(client, riya, "u3@demo.vibeloop.app", "admin")
    i = client.post("/ent/campaigns", json=plan(all=True), headers=riya).json()["id"]; a = client.post(f"/ent/campaigns/{i}/send", headers=riya).json()["approvalId"]
    monkeypatch.setitem(BASE["features"], "entCampaigns", False); r = client.post(f"/ent/approvals/{a}", json={"approve": True}, headers=h); print(r.status_code, r.text[:200]); assert made(camp) == []

def test_the_company_month_holds_with_twenty_at_once(client, admin, co):      # noqa: F811
    limits(client, admin, co, monthlySpend=1000); ks = [campaign(co, brand(co, n)) for n in ("Aa Foods", "Bb Foods")]
    got = together([lambda i=i: spend(co, f"p{i}", 100, ks[i % 2]) for i in range(20)]); assert sum(got) == 10

def test_small_raises_at_once_never_pass_the_limit_for_one_person(client, admin, riya, camp, monkeypatch):      # noqa: F811
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "entBudgets", True); limits(client, admin, camp, approvalAbove=1000); bs = [brand(camp, f"B{i} Foods") for i in range(6)]
    for b in bs: budget(camp, "brand", b, total=100)
    got = together([lambda b=b: client.put("/ent/budgets", json={"items": [{"level": "brand", "ref": b, "total": 500}]}, headers=riya) for b in bs])
    print([g.text[:80] for g in got]); st = [g.json().get("status") for g in got]; assert st.count("saved") == 2 and st.count("waiting") == 4
    with SessionLocal() as db: ids = list(db.scalars(select(EntApproval.id).where(EntApproval.status == "waiting")))
    assert all(client.post(f"/ent/approvals/{i}", json={"approve": True}, headers=riya).status_code == 403 for i in ids)
    h, _ = member(client, riya, "u3@demo.vibeloop.app", "admin"); h2, _ = member(client, riya, "u5@demo.vibeloop.app", "admin")
    assert sorted(g.status_code for g in together([lambda x=x: client.post(f"/ent/approvals/{ids[0]}", json={"approve": True}, headers=x) for x in (h, h2)])) == [200, 409]

def test_a_lower_budget_does_not_keep_the_bigger_budgets_price(client, admin, riya, camp, monkeypatch):      # noqa: F811
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "entSlabs", True); monkeypatch.setitem(BASE["features"], "adsBudgetChange", True); b = brand(camp, "Aa Foods")
    with SessionLocal() as db: db.add(EntPrice(company_id=camp, charge="view", on=True, model={"type": "volume", "tiers": [{"from": 1, "to": 99, "unit": 9000}, {"from": 100, "unit": 6000}]})); db.commit()
    i = client.post("/ent/campaigns", json=plan(1_000_000, brandIds=[b]), headers=riya).json()["id"]; assert client.post(f"/ent/campaigns/{i}/send", headers=riya).status_code == 200
    k = made(camp)[0].id; r = client.post(f"/admin/campaigns/{k}/review", json={"action": "approve", "note": "ok"}, headers=admin); print("review", r.status_code, r.text[:200])
    assert made(camp)[0].cpm_rate == 6000
    r = client.put(f"/business/campaigns/{k}/budget", json={"budget": 10_000, "reason": "smaller please"}, headers=riya); print("budget", r.status_code, r.text[:200])
    assert r.status_code == 200, r.text
    c = made(camp)[0]; assert c.cpm_rate == 9000

@pytest.mark.parametrize("status", ["frozen", "closed"])
def test_a_frozen_company_is_not_shown_or_charged(client, admin, riya, camp, status):      # noqa: F811
    from app.adult import is_known_adult      # noqa: F401
    b = brand(camp, "Aa Foods"); ks = [campaign(camp, b), campaign(camp, b)]; n = M.now_ms()
    with SessionLocal() as db:
        for k, p in zip(ks, ("cpm", "fixed")): c = db.get(A.Campaign, k); c.status, c.pricing, c.placements, c.start_at = "active", p, ["feed"], n - 1000
        db.commit(); u = db.scalar(select(M.User).where(M.User.handle != "x").order_by(M.User.id.desc()))
        before = [RA.eligible(db, u, db.get(A.Campaign, k), "feed", n) for k in ks]
        db.get(EntCompany, camp).status = status; db.commit(); print("before", before)
        assert [RA.eligible(db, u, db.get(A.Campaign, k), "feed", n) for k in ks] == [False, False]
    assert not spend(camp, "f1", 100, ks[0])
    with SessionLocal() as db: assert [x.status_code for x in [client.post("/ent/campaigns", json=plan(all=True), headers=riya)]] in ([403], [404])

def test_part_of_the_company_reaches_no_other_money(client, admin, riya, camp, monkeypatch):      # noqa: F811
    from app.config_resolver import BASE
    for f in ("entBudgets", "entPayments", "entDeals", "entSlabs"): monkeypatch.setitem(BASE["features"], f, True)
    with SessionLocal() as db: x = db.get(EntCompany, camp); x.features = {**x.features, "payments": True, "deals": True}; db.commit()
    limits(client, admin, camp, approvalAbove=0); a, b = brand(camp, "Aa Foods"), brand(camp, "Bb Foods"); ba, bb = budget(camp, "brand", a, total=100), budget(camp, "brand", b, total=777_123); budget(camp, total=999_321)
    pay = client.post("/ent/payments", json={"split": {b: 60_000}, "idem": "pay-00001"}, headers=riya).json()["id"]; i = client.post("/ent/campaigns", json=plan(brandIds=[b]), headers=riya).json()["id"]; ap = client.post(f"/ent/campaigns/{i}/send", headers=riya).json()["approvalId"]
    n = M.now_ms(); d = client.post("/ent/deals", json={"title": "Secret deal", "scope": {"brandIds": [b]}, "startAt": n, "endAt": n + 86_400_000}, headers=riya).json()
    for j, role in enumerate(("manager", "billing_manager", "marketing_manager", "analyst", "lead_operator", "read_only")):
        mail = f"u{(3, 5, 2, 4, 1, 6)[j]}@demo.vibeloop.app"
        try: h, uid = member(client, riya, mail, role)
        except Exception as e: print("no member", role, str(e)[:80]); continue
        scoped(camp, uid, brand_ids=[a])
        for p in ("budgets", "payments", "approvals", "approvals?status=all", "campaigns", "deals", "dashboard", "prices", f"campaigns/{i}", f"campaigns/{i}/report", "invoices/2026-12"):
            t = client.get(f"/ent/{p}", headers=h); assert not any(s in t.text for s in (b, bb, "777123", "999321", "Secret deal", pay, i if i not in p else "\0")), (role, p, t.text[:300])
        for m, p, j_ in (("POST", f"approvals/{ap}", {"approve": True}), ("POST", f"approvals/{ap}/withdraw", None), ("POST", f"payments/{pay}/pay", None), ("POST", f"campaigns/{i}/stop", None), ("PUT", f"campaigns/{i}", plan(brandIds=[a])), ("POST", f"deals/{d['id']}/stop", None), ("POST", f"deals/{d['id']}/use", None),
                         ("PUT", "budgets", {"items": [{"level": "brand", "ref": b, "total": 1}]}), ("POST", "budgets/move", {"level": "brand", "src": b, "dst": a, "window": "total", "amount": 10}), ("POST", "payments", {"split": {a: 60_000}, "idem": "pay-00009"})):
            assert client.request(m, f"/ent/{p}", json=j_, headers=h).status_code in (403, 404), (role, m, p)
    with SessionLocal() as db: assert db.get(EntApproval, ap).status == "waiting" and db.get(EntBudget, bb).total == 777_123

def test_the_budget_route_does_not_skip_the_second_person(client, admin, riya, camp, monkeypatch):      # noqa: F811
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "adsBudgetChange", True); b = brand(camp, "Aa Foods"); i = client.post("/ent/campaigns", json=plan(100_000, brandIds=[b]), headers=riya).json()["id"]; client.post(f"/ent/campaigns/{i}/send", headers=riya)
    with SessionLocal() as db: db.get(A.Campaign, db.scalar(select(A.Campaign.id).where(A.Campaign.advertiser_id == camp))).status = "approved"; db.commit()      # pending ones can't be changed at all
    limits(client, admin, camp, approvalAbove=0); r = client.put(f"/business/campaigns/{made(camp)[0].id}/budget", json={"budget": 300_000, "reason": "more please"}, headers=riya); print("budget", r.status_code, r.text[:200]); assert made(camp)[0].budget == 100_000

def test_a_raise_while_the_ad_is_charged_does_not_lock_up(client, admin, riya, camp, monkeypatch):      # noqa: F811
    """A charge holds the campaign and then wants the wallet (ad_event, ad_outcomes.bill). A raise has to take them in the same order."""
    import threading, time
    from sqlalchemy.exc import OperationalError
    from app import routes_ad_billing as BILL
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "adsBudgetChange", True); b = brand(camp, "Aa Foods"); budget(camp, "brand", b, total=50_000_000); k = campaign(camp, b)
    with SessionLocal() as db: db.get(A.Campaign, k).status = "active"; db.commit()
    for n in range(3):
        held = threading.Event()
        def charge():
            with SessionLocal() as db:
                try:
                    c = db.get(A.Campaign, k, with_for_update=True); held.set(); time.sleep(1.5)
                    db.get(A.Advertiser, camp, with_for_update=True)
                    assert BILL.can_spend(db, camp, 100, M.now_ms(), k) == 100
                    c.spent += 100; RA.wallet_add(db, camp, "spend", -100, idem=f"live{n}", campaign_id=k); db.commit(); return "charged"
                except OperationalError as e: held.set(); return f"deadlock {type(e.orig).__name__}"
        def raise_():
            held.wait(20)
            try: r = client.put(f"/business/campaigns/{k}/budget", json={"budget": 1_000_100 + n * 100, "reason": "more please"}, headers=riya); return r.status_code
            except OperationalError as e: return f"deadlock {type(e.orig).__name__}"
        assert together([charge, raise_]) == ["charged", 200], n
    with SessionLocal() as db: c = db.get(A.Campaign, k); assert (c.spent, c.budget) == (300, 1_000_300)
