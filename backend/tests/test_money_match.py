"""payMatch (booking27 A2): each payment and refund against its company, money out against the bank, late payouts by payment, and one list of problems that keeps what a later file doesn't explain."""
import datetime as dt
import pytest
from app import journal as J, models as M, models_recon as R, money_match as MM, money_sending as MS, pay_more as PM, pay_orders as PO, recon_exceptions as X
from app.config_resolver import BASE
from app.db import SessionLocal

@pytest.fixture
def plus(monkeypatch, client):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], MM.SWITCH, True); cache.clear(); yield monkeypatch
    cache.clear()
    with SessionLocal() as db: db.query(R.ReconRun).filter(R.ReconRun.kind.in_(("company", "bank"))).delete(); db.commit()

def pay(status="paid", amount=10_000, provider="payu", ago=2 * MM.DAY, **k):
    with SessionLocal() as db:
        at = M.now_ms() - ago; o = M.Order(user_id="u1", kind="service", ref_id="", amount=amount, provider=provider, status=status, provider_ref=M.nid("ref"), at=at, paid_at=at if status in ("paid", "refunded") else None, test_mode=False, **k); db.add(o); db.commit(); return o.id
TODAY = lambda: dt.datetime.now(MS.IST).date().isoformat()      # noqa: E731

def test_off_there_is_no_page_no_call_and_no_money_out(client, admin):
    assert client.get("/admin/money/match", headers=admin).status_code == 404 and client.post("/admin/money/match/run", headers=admin).status_code == 404
    assert client.post("/admin/money/bank-check", headers=admin, json={"rows": [{"date": TODAY(), "amount": -5}]}).status_code == 422
    with SessionLocal() as db:
        assert MM.daily(db) is None; n = db.query(R.ReconRun).filter_by(kind="bank").count()
        assert "kept" not in client.post("/admin/money/bank-check", headers=admin, json={"rows": [{"date": TODAY(), "amount": 5}]}).json() and db.query(R.ReconRun).filter_by(kind="bank").count() == n

def test_the_company_is_asked_about_every_payment_and_refund(client, admin, riya, plus):
    good, other, gone, late_, down = pay(), pay(), pay(), pay("failed"), pay(); back, lost = pay(), pay(); says = {good: {"state": "paid"}, other: {"state": "mismatch", "why": "gateway shows 9 paid, order is 10000"}, gone: {"state": "dead"}, late_: {"state": "paid"}, down: {"state": "down"}}
    with SessionLocal() as db:
        for o, st in ((back, "processed"), (lost, "processed")): db.add(R.Refund(id=f"rf_{o[-8:]}", order_id=o, amount=100, status=st, provider_ref="r1", requested_by="t", at=M.now_ms() - MM.DAY))
        db.commit()
    from app import routes_recon as RR
    asked = []; plus.setattr(PO, "may_ask", lambda db, o: True); plus.setattr(PO, "ask", lambda db, o, **k: asked.append(o.id) or says.get(o.id, {"state": "paid"})); plus.setattr(RR, "_look_up", lambda db, r: {"status": "failed", "ref": "r1"} if r.order_id == back else None)
    assert client.post("/admin/money/match/run", headers=riya).status_code == 403 and client.post("/admin/money/match/run", headers=admin).json() == {"asked": True} and client.get("/admin/money/match", headers=admin).json()["asked"]
    with SessionLocal() as db: done = MM.daily(db); assert done["summary"]["payments"] >= 7 and done["summary"]["refunds"] >= 2 and done["summary"]["noAnswer"] >= 1 and MM.daily(db) is None      # once a day
    kinds = {i["orderId"]: i["kind"] for i in client.get("/admin/money/exceptions", headers=admin).json()["items"]}
    assert good in asked and good not in kinds and down not in kinds and (kinds[other], kinds[gone], kinds[late_], kinds[back], kinds[lost]) == ("company_other_amount", "company_not_paid", "company_says_paid", "refund_differs", "refund_not_there")
    with SessionLocal() as db: assert db.get(M.Order, late_).status == "failed" and db.get(M.Order, gone).status == "paid"      # it only reads
    row = client.get("/admin/money/match", headers=admin).json()["rows"][0]; assert row["kind"] == "company" and row["problems"] >= 5

def test_nothing_real_is_asked_without_the_owners_yes(plus):
    i = pay(); called = []; plus.setattr(PO, "ask", lambda *a, **k: called.append(1) or {"state": "dead"})
    with SessionLocal() as db: r = MM.company(db); assert not called and r["summary"]["notAllowed"] >= 1 and r["summary"]["payments"] == 0 and i

def test_late_payouts_are_named_by_payment(plus):
    a, b = pay(amount=30_000, ago=20 * MM.DAY), pay(amount=20_000, ago=15 * MM.DAY)
    with SessionLocal() as db:
        plus.setattr("app.money_limits.get", lambda db, k: 2 if k.startswith("settleDays_") else 0); plus.setattr(PM, "coming", lambda db: {"late": 20_000}); got = [x["orderId"] for x in MM.late(db)]; assert b in got and a not in got      # the oldest was paid out first
        plus.setattr(PM, "coming", lambda db: {"late": None}); assert MM.late(db) == []

def test_money_out_is_compared_and_what_nobody_explains_stays(client, admin, plus):
    day = TODAY(); check = lambda *rows: client.post("/admin/money/bank-check", headers=admin, json={"rows": [{"date": day, "amount": n, "text": t} for n, t in rows]}).json()      # noqa: E731
    with SessionLocal() as db:
        J.post(db, "shop_payout", [("shop_payable", "st1", 70_011), ("bank", None, -70_011)], idem=M.nid("a"), ref="st1", memo="UTR700110")
        for n in (30_001, 40_002): J.post(db, "shop_job_pay", [("shop_delivery_cost", None, n), ("bank", None, -n)], idem=M.nid("b"), ref="drv1", memo="UTR700030")      # two jobs, one transfer
        J.post(db, "payout", [("creator_payable", "usr_riya", 5_005), ("bank", None, -5_005)], idem=M.nid("c"), ref="po1", memo="UTR500500")
        J.post(db, "payout", [("creator_payable", "usr_riya", 8_008), ("bank", None, -8_008)], idem=M.nid("d"), ref="po2", memo="UTR800800"); db.commit()
    r = check((-70_011, "IMPS UTR700110 Selvi Foods"), (-70_003, "NEFT/UTR700030"), (-5_055, "UTR500500 Riya"), (-999, "ATM Ramesh Kumar 998877"), (-999, "ATM Ramesh Kumar 998877"))
    out = [x for x in r["notAtBank"] if x["amount"] < 0]; assert r["agree"] == 2 and {x["ref"] for x in out} >= {"UTR500500", "UTR800800"} and r["kept"]["issues"] >= 4
    box = lambda st="open": {i["key"]: i for i in client.get(f"/admin/money/exceptions?status={st}", headers=admin).json()["items"] if i["kind"].startswith("bank_")}      # noqa: E731
    b = box(); assert "bank_other_amount:UTR500500" in b and sum(i["kind"] == "bank_unknown" and "998877" in i["detail"] for i in b.values()) == 2 and any("UTR800800" in i["detail"] for i in b.values()) and "Ramesh" not in str(b)      # no name is kept; the same line twice is two problems
    k = "bank_other_amount:UTR500500"; assert client.put(f"/admin/money/exceptions/{k}", headers=admin, json={"status": "investigating"}).json()["history"][0]["to"] == "investigating"
    assert client.put(f"/admin/money/exceptions/{k}", headers=admin, json={"status": "resolved", "note": "typed wrongly, corrected"}).json()["history"][-1] | {"at": 0} == {"by": client.get("/me", headers=admin).json()["handle"], "at": 0, "from": "investigating", "to": "resolved"} and k in box("resolved")
    check((-70_011, "UTR700110"), (-70_003, "UTR700030"), (-5_005, "UTR500500"), (-8_008, "UTR800800")); assert not any("UTR" in i["detail"] or "998877" in i["detail"] for i in box().values())      # a later file of the same day is the truth for that day

def test_only_numbers_of_a_transfer_are_kept():
    assert MM.refs("NEFT CR-HDFC0001234-RAMESH KUMAR-UTR998877") and "RAMESH" not in MM.refs("NEFT CR HDFC0001234 RAMESH KUMAR UTR998877") and MM.refs("RAMESH KUMAR") == ""


def test_a_day_without_a_bank_file_is_said(client, admin, plus):
    """Money moved and no file came: one line, once the next day is over too; a file that covers the days ends it."""
    day = lambda n: (dt.datetime.now(MS.IST) + dt.timedelta(days=n)).date().isoformat()      # noqa: E731
    with SessionLocal() as db:
        J.post(db, "payout", [("creator_payable", "usr_riya", 1_001), ("bank", None, -1_001)], idem=M.nid("nf"), ref="po9", memo="UTR100100"); db.commit(); now = M.now_ms(); D = 86_400_000
        said = MM.no_file(db, now + 2 * D); assert [x["kind"] for x in said] == ["bank_no_file"] and "Load the bank's file" in said[0]["detail"]
        db.add(R.ReconRun(by="t", kind="bank", summary={"from": day(-400), "to": day(-1)}, issues=[])); db.commit()
        assert MM.no_file(db, now) == [] and len(MM.no_file(db, now + 2 * D)) == 1      # today isn't over: not yet late
        db.add(R.ReconRun(by="t", kind="bank", summary={"from": day(0), "to": day(1)}, issues=[])); db.commit(); assert MM.no_file(db, now + 2 * D) == []
