"""Enterprise budgets: the tightest limit decides, parallel charges never pass it, refunds go back to the day they were charged on, and loosening a limit takes a second person."""
from concurrent.futures import ThreadPoolExecutor
import pytest
from sqlalchemy import select
from app import enterprise_budgets as EB, models as M, models_ads as A, routes_ad_billing as BILL
from app.db import SessionLocal
from app.enterprise_models import EntApproval, EntBudget, EntCampaignItem, EntCharge
from app.routes_advertisers import wallet, wallet_add
from tests.test_enterprise import brand, member, on as _on, open_company      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated"); on = _on

@pytest.fixture
def co(client, admin, riya, on, monkeypatch):
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "entBudgets", True)
    cid = open_company(client, admin, riya)
    with SessionLocal() as db: wallet_add(db, cid, "topup", 10_000_000, "t:1"); db.commit()
    return cid

def limits(c, admin, cid, **l):
    """As finance staff would set them; their own second person is tested in test_enterprise."""
    from app.enterprise_models import EntCompany
    with SessionLocal() as db: x = db.get(EntCompany, cid); x.limits = {**x.limits, **l}; db.commit()

def budget(cid, level="company", ref="", **k):
    with SessionLocal() as db: b = EntBudget(company_id=cid, level=level, ref=ref, **k); db.add(b); db.commit(); return b.id

def campaign(cid, bid="", zone="", branch=""):
    with SessionLocal() as db:
        c = A.Campaign(advertiser_id=cid, name="C", budget=1_000_000, start_at=0, end_at=2**41, creative={"brandId": bid} if bid else {}); db.add(c); db.flush()
        if zone or branch: db.add(EntCampaignItem(campaign_id=c.id, ent_id="e", company_id=cid, brand_id=bid, zone=zone, branch_id=branch))
        db.commit(); return c.id

def spend(cid, idem, amt, camp=None):
    with SessionLocal() as db:
        db.get(A.Advertiser, cid, with_for_update=True)
        if BILL.can_spend(db, cid, amt, M.now_ms(), camp) < amt: return False
        wallet_add(db, cid, "spend", -amt, idem=idem, campaign_id=camp); db.commit(); return True

def row(b):
    with SessionLocal() as db: x = db.get(EntBudget, b); return x.spent, x.spent_day, x.spent_month


def test_a_new_company_spends_nothing_until_staff_say_so(client, admin, co):
    assert not spend(co, "a", 100); limits(client, admin, co, monthlySpend=500); assert spend(co, "b", 400) and not spend(co, "c", 200) and spend(co, "d", 100)


def test_the_tightest_budget_decides_and_each_counts(client, admin, co):
    limits(client, admin, co, monthlySpend=1_000_000); x, y = brand(co, "Nila Kitchen"), brand(co, "Chai Corner")
    all_, bx, z = budget(co, total=1000), budget(co, "brand", x, daily=300), budget(co, "zone", "North", monthly=200); cx, cy, cn = campaign(co, x), campaign(co, y), campaign(co, x, zone="North")
    assert spend(co, "1", 300, cx) and not spend(co, "2", 1, cx) and spend(co, "3", 500, cy) and not spend(co, "4", 201, cy) and not spend(co, "5", 100, cn)      # brand X is used up for today
    assert row(all_) == (800, 800, 800) and row(bx) == (300, 300, 300) and row(z) == (0, 0, 0)
    with SessionLocal() as db: b = db.get(EntBudget, bx); b.day = "2020-01-01"; db.commit()      # the next India day
    assert spend(co, "6", 100, cn) and row(bx) == (400, 100, 400) and row(z) == (100, 100, 100) and row(all_)[0] == 900


def test_twenty_at_once_never_pass_the_limit_and_the_same_charge_counts_once(client, admin, co):
    limits(client, admin, co, monthlySpend=1_000_000); b = budget(co, total=1000)
    def raw(i):      # straight at the money, without asking for room first
        with SessionLocal() as db:
            try: EB.charge(db, co, f"p{i}", 100, None, M.now_ms()); db.commit(); return 1
            except Exception: db.rollback(); return 0
    with ThreadPoolExecutor(20) as ex: assert sum(ex.map(raw, range(20))) == 10
    assert row(b) == (1000, 1000, 1000)
    with SessionLocal() as db:
        EB.charge(db, co, "p-same", 0, None, M.now_ms()); old = db.scalars(select(EntCharge.idem).where(EntCharge.amount == 100)).first(); EB.charge(db, co, old, 100, None, M.now_ms()); db.commit()
        with pytest.raises(Exception, match="another amount"): EB.charge(db, co, old, 50, None, M.now_ms())
    assert row(b)[0] == 1000


def test_a_refused_charge_takes_nothing_from_the_wallet(client, admin, co):
    limits(client, admin, co, monthlySpend=1_000_000); budget(co, total=50)
    with SessionLocal() as db:
        before = wallet(db, co)
        with pytest.raises(Exception, match="limit is reached"): wallet_add(db, co, "spend", -100, idem="late")
        db.rollback(); assert wallet(db, co) == before


def test_a_refund_goes_back_to_its_own_day(client, admin, co):
    limits(client, admin, co, monthlySpend=1_000_000); b = budget(co, total=1000, daily=500); c = campaign(co); spend(co, "old", 400, c)
    with SessionLocal() as db:      # that was another month
        for r in db.scalars(select(EntCharge)): r.at = 1_600_000_000_000
        db.get(EntBudget, b).day = "2020-09-13"; db.get(EntBudget, b).month = "2020-09"; db.commit()
    spend(co, "new", 100, c); assert row(b) == (500, 100, 100)
    with SessionLocal() as db: wallet_add(db, co, "refund", 400, idem="r1", of="old", campaign_id=c); db.commit()
    assert row(b) == (100, 100, 100)                                                                             # today's count is untouched
    with SessionLocal() as db: wallet_add(db, co, "refund", 60, idem="r2", campaign_id=c); wallet_add(db, co, "refund", 60, idem="r2", campaign_id=c); db.commit()
    assert row(b) == (40, 40, 40)
    with SessionLocal() as db: wallet_add(db, co, "refund", 9999, idem="r3", campaign_id=c); db.commit()
    assert row(b) == (0, 0, 0)                                                                                   # never below nothing


def test_tightening_is_immediate_loosening_takes_somebody_else(client, admin, riya, co):
    p = "/ent/budgets"; put = lambda h, **k: client.put(p, json={"items": [{"level": "company", **k}]}, headers=h).json()      # noqa: E731
    assert put(riya, total=1000)["status"] == "saved" and put(riya, total=500)["status"] == "saved"
    r = put(riya, total=900); assert r["status"] == "waiting" and client.get(p, headers=riya).json()["items"][0]["total"] == 500
    a = f"/ent/approvals/{r['approvalId']}"; assert client.post(a, json={"approve": True}, headers=riya).status_code == 403                       # not by the one who asked
    h, uid = member(client, riya, "u2@demo.vibeloop.app", "billing_manager"); assert client.post(a, json={"approve": True}, headers=h).status_code == 404      # nothing shared with them yet
    client.put(f"/ent/people/{uid}/scope", json={"all": True}, headers=riya); assert client.get("/ent/approvals", headers=h).json()["items"][0]["canDecide"] is True
    assert client.post(a, json={"approve": True}, headers=h).json()["status"] == "approved" and client.get(p, headers=riya).json()["items"][0]["total"] == 900
    assert client.post(a, json={"approve": True}, headers=h).status_code == 409
    r = put(riya, total=2000); put(riya, total=100); assert client.post(f"/ent/approvals/{r['approvalId']}", json={"approve": True}, headers=h).json()["status"] == "void"      # changed since it was asked
    assert client.get(p, headers=riya).json()["items"][0]["total"] == 100 and put(riya)["status"] == "waiting"                                        # a limit that goes away always waits
    r = put(h, total=300); assert client.post(f"/ent/approvals/{r['approvalId']}/withdraw", headers=riya).status_code == 404 and client.post(f"/ent/approvals/{r['approvalId']}/withdraw", headers=h).json()["status"] == "refused"


def test_small_steps_are_counted_together(client, admin, riya, co):
    limits(client, admin, co, approvalAbove=1000); put = lambda t: client.put("/ent/budgets", json={"items": [{"level": "company", "total": t}]}, headers=riya).json()["status"]      # noqa: E731
    assert [put(t) for t in (100, 600, 1100, 1101)] == ["saved", "saved", "saved", "waiting"]
    with SessionLocal() as db:
        for r in db.scalars(select(EntApproval)): r.at -= 90_000_000
        db.commit()
    assert put(1200) == "saved"


def test_moving_between_brands_and_what_is_refused(client, admin, riya, co):
    x, y = brand(co, "Nila Kitchen"), brand(co, "Chai Corner"); mv = lambda **k: client.post("/ent/budgets/move", json={"level": "brand", "src": x, "dst": y, "window": "total", "amount": 300, **k}, headers=riya)      # noqa: E731
    assert mv().status_code == 409; client.put("/ent/budgets", json={"items": [{"level": "brand", "ref": b, "total": 500} for b in (x, y)]}, headers=riya)
    assert mv(amount=501).status_code == 409 and mv(dst=x).status_code == 400 and mv(dst="brd_x").status_code == 404 and mv(amount=-5).status_code == 422
    limits(client, admin, co, approvalAbove=10_000_000); r = mv().json(); assert r["status"] == "waiting"                                   # a move always waits
    h, uid = member(client, riya, "u2@demo.vibeloop.app", "billing_manager"); client.put(f"/ent/people/{uid}/scope", json={"brandIds": [x]}, headers=riya)
    assert client.post(f"/ent/approvals/{r['approvalId']}", json={"approve": True}, headers=h).status_code == 404                            # only one of the two brands is theirs
    assert [b["ref"] for b in client.get("/ent/budgets", headers=h).json()["items"]] == [x] and client.get("/ent/budgets", headers=h).json()["company"] is None
    assert client.put("/ent/budgets", json={"items": [{"level": "company", "total": 1}]}, headers=h).status_code == 404 and client.put("/ent/budgets", json={"items": [{"level": "brand", "ref": y, "total": 1}]}, headers=h).status_code == 404
    client.put(f"/ent/people/{uid}/scope", json={"all": True}, headers=riya); client.post(f"/ent/approvals/{r['approvalId']}", json={"approve": True}, headers=h)
    assert {b["ref"]: b["total"] for b in client.get("/ent/budgets", headers=riya).json()["items"]} == {x: 200, y: 800}


def test_alerts_and_the_switch(client, admin, riya, co, monkeypatch):
    from app.config_resolver import BASE
    limits(client, admin, co, monthlySpend=1_000_000); budget(co, total=1000); spend(co, "1", 790); spend(co, "2", 20); spend(co, "3", 190)
    with SessionLocal() as db: t = [n.title for n in db.scalars(select(M.Notice).where(M.Notice.kind == "business")) if "budget" in n.title]; assert len(t) == 2 and "80%" in t[0] + t[1] and "100%" in t[0] + t[1]
    assert client.get("/ent/dashboard", headers=riya).json()["alerts"][0]["percent"] == 100
    monkeypatch.setitem(BASE["features"], "entBudgets", False)
    assert client.get("/ent/budgets", headers=riya).status_code == 404 and client.put("/ent/budgets", json={"items": [{"level": "company"}]}, headers=riya).status_code == 404 and not spend(co, "4", 1)      # switching off never lifts a limit


def test_an_ordinary_business_is_untouched(client, riya):
    with SessionLocal() as db: a = A.Advertiser(owner_id="u3", business_name="Plain", email="p@x.example", category="other"); db.add(a); db.commit(); aid = a.id
    with SessionLocal() as db: wallet_add(db, aid, "topup", 500, "t:p"); wallet_add(db, aid, "spend", -100, "s:p"); db.commit(); assert BILL.can_spend(db, aid, 400, M.now_ms()) == 400 and not db.scalar(select(EntCharge.idem).limit(1))
