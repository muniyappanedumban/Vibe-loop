"""Pay in parts (payParts, OFF): each part is begun by the person, the thing opens with the last one, refunds go back on the parts."""
import pytest
from sqlalchemy import func, select
from app import models as M, pay_parts as PP
from app.db import SessionLocal
from app.models_recon import Refund
from tests.test_price_book import second
from tests.test_subs_lifecycle import DAY, fake_provider, pay, setup      # noqa: F401
from tests.test_v5 import set_features
pytestmark = pytest.mark.usefixtures("dated")
P, H = "plan_backstage", {"X-Pay-Parts": "1"}; RULE = {"on": True, "least": 5000, "count": 3, "first": 40, "days": 30, "wait": 5, "reason": "First try of parts"}

@pytest.fixture()
def open_(client, admin):
    setup(client, admin); set_features(client, admin, payParts=True); second(client, client.put("/admin/money/parts/subscription", headers=admin, json=RULE))
def buy(c, h, **x): return c.post("/money/subscribe", headers={**h, **H}, json={"planId": P, **x})
def books(db, acc):
    from app.journal import JournalEntry, JournalLine as L
    return int(db.scalar(select(func.coalesce(func.sum(L.amount), 0)).join(JournalEntry, JournalEntry.id == L.entry_id).where(L.account == acc)) or 0)
def all_parts(c, h):
    r = buy(c, h).json(); oid = r["parts"]["id"]; pay(r["orderId"])
    for _ in range(2): pay(c.post(f"/me/orders/{oid}/parts/pay", headers=h).json()["orderId"])
    return oid

def test_off_no_rule_and_who_may(client, admin, riya):
    from app.config_resolver import BASE
    setup(client, admin); assert BASE["features"]["payParts"] is False and client.get("/money/parts?kind=subscription&amount=9900", headers=riya).json() is None and buy(client, riya).status_code == 409
    set_features(client, admin, payParts=True); assert client.get("/money/parts?kind=subscription&amount=9900", headers=riya).json() is None      # no numbers typed: not offered
    assert client.put("/admin/money/parts/tip", headers=admin, json=RULE).status_code == 404 and client.get("/admin/money/parts", headers=riya).status_code == 403
    r = client.put("/admin/money/parts/subscription", headers=admin, json=RULE); assert r.status_code == 202; second(client, r)
    ps = client.get("/money/parts?kind=subscription&amount=9900", headers=riya).json()["parts"]; assert [p["amount"] for p in ps] == [3960, 2970, 2970] and sum(p["amount"] for p in ps) == 9900
    assert client.get("/money/parts?kind=subscription&amount=4900", headers=riya).json() is None and client.get("/money/parts?kind=tip&amount=9900", headers=riya).json() is None
    assert client.post("/money/subscribe", headers=riya, json={"planId": P}).json().get("parts") is None      # without the header: one payment, as before

def test_opens_with_the_last_part_only(client, admin, riya, open_):
    sub = lambda: client.get("/me/subscription", headers=riya).json()["subscription"]      # noqa: E731
    r = buy(client, riya).json(); oid = r["parts"]["id"]; total = r["parts"]["total"]; assert r["amount" if "amount" in r else "status"] and r["parts"]["paid"] == 0 and buy(client, riya).json()["orderId"] == r["orderId"]      # a second tap: the same part
    pay(r["orderId"]); d = client.get(f"/me/orders/{oid}", headers=riya).json(); assert sub() is None and d["parts"]["paid"] == r["parts"]["parts"][0]["amount"] and d["parts"]["next"]["n"] == 2 and not d["canCancel"]
    db = SessionLocal(); assert -books(db, "parts_held") == d["parts"]["paid"] and books(db, "revenue_subscription") == 0; db.close()
    b = client.post(f"/me/orders/{oid}/parts/pay", headers=riya).json(); assert client.get(f"/me/orders/{b['orderId']}", headers=riya).json()["partOf"]["id"] == oid; pay(b["orderId"]); assert sub() is None
    pay(client.post(f"/me/orders/{oid}/parts/pay", headers=riya).json()["orderId"]); assert sub()["planId"] == P and client.get(f"/me/orders/{oid}", headers=riya).json()["status"] == "paid"
    db = SessionLocal(); assert books(db, "parts_held") == 0 and -sum(books(db, k) for k in ("deferred_revenue", "revenue_subscription", "tax_payable")) == total and books(db, "gateway_clearing") == total; db.close()
    assert client.post(f"/me/orders/{oid}/parts/pay", headers=riya).status_code == 409
    s = client.get("/admin/finance/sales?includeTest=true", headers=admin).json(); assert "part" not in str([i.get("kind") for i in s.get("items", [])])

def test_stop_and_missed_days_give_all_back(client, admin, riya, open_):
    r = buy(client, riya).json(); oid = r["parts"]["id"]; pay(r["orderId"]); nxt = client.post(f"/me/orders/{oid}/parts/pay", headers=riya).json()["orderId"]
    assert client.post(f"/me/orders/{oid}/void", headers=riya, json={}).status_code in (404, 405, 409)
    assert client.post(f"/me/orders/{oid}/parts/stop", headers=riya).json()["state"] == "ended"; db = SessionLocal()
    x = db.scalars(select(Refund).where(Refund.order_id == r["orderId"])).all(); assert [i.amount for i in x] == [r["parts"]["parts"][0]["amount"]] and db.get(M.Order, nxt).status == "voided" and db.get(M.Order, oid).status == "voided"
    r = buy(client, riya).json(); pay(r["orderId"]); oid = r["parts"]["id"]; due = r["parts"]["parts"][1]["due"]
    assert PP.tick(db, due - 10 * DAY) == 0 and PP.tick(db, due - 2 * DAY) == 1 and PP.tick(db, due - 2 * DAY) == 0 and PP.tick(db, due + DAY) == 1 and PP.tick(db, due + 2 * DAY) == 0      # told twice, nothing taken
    assert PP.tick(db, due + 6 * DAY) == 1; db.expire_all(); assert db.get(M.Order, oid).status == "voided" and db.scalar(select(func.count()).select_from(Refund).where(Refund.order_id == r["orderId"])) == 1; db.close()

def test_refund_goes_on_the_parts_and_ends_the_plan(client, admin, riya, open_):
    oid = all_parts(client, riya); total = client.get(f"/me/orders/{oid}", headers=riya).json()["amount"]
    r = client.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "reason": "Asked for it"}); assert r.status_code == 200, r.text
    assert client.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "reason": "Twice"}).status_code == 409
    db = SessionLocal(); ids = [(x.id, x.order_id) for x in db.scalars(select(Refund))]; assert len(ids) == 3 and all(o.startswith("ord_") for _, o in ids); db.close()
    for i, (rid, _) in enumerate(ids):
        assert client.put(f"/admin/money/refunds/{rid}", headers=admin, json={"status": "processed", "providerRef": f"rfnd_{i}"}).status_code == 200
        assert (client.get("/me/subscription", headers=riya).json()["subscription"] is None) is (i == 2)      # it ends when all has gone back
    db = SessionLocal(); assert db.get(M.Order, oid).status == "refunded" and books(db, "parts_held") == 0 and books(db, "gateway_clearing") == 0 and books(db, "revenue_subscription") + books(db, "tax_payable") == 0
    assert db.scalar(select(func.sum(Refund.amount)).where(Refund.order_id == oid)) == total; db.close()
    from app.routes_recon import ledger_check
    db = SessionLocal(); assert not [i for i in ledger_check(db)[1] if i["severity"] == "error"]; db.close()

def test_a_part_of_an_open_order_is_not_refunded_alone_and_late_money_goes_back(client, admin, riya, open_):
    r = buy(client, riya).json(); oid = r["parts"]["id"]; pay(r["orderId"]); assert client.post("/admin/money/refunds", headers=admin, json={"orderId": r["orderId"], "reason": "Only this"}).status_code == 409
    nxt = client.post(f"/me/orders/{oid}/parts/pay", headers=riya).json()["orderId"]; client.post(f"/me/orders/{oid}/parts/stop", headers=riya); pay(nxt)
    db = SessionLocal(); assert db.get(M.Order, nxt).status == "voided" and db.get(M.KV, ("money_after", nxt)).value["amount"] == r["parts"]["parts"][1]["amount"]; db.close()

def test_a_lost_dispute_on_a_part(client, admin, riya, open_):
    from app import disputes as D
    oid = all_parts(client, riya); db = SessionLocal(); p = db.scalars(select(M.Order).where(M.Order.kind == "part")).first(); n = p.amount; pid = p.id
    d = D.open_dispute(db, "razorpay", "disp_1", pid, n, "fraud", "test"); db.commit(); D.resolve(db, dict(d), "lost", "test"); db.commit()
    assert db.get(M.Order, pid, populate_existing=True).status == "chargeback" and db.get(M.Order, oid, populate_existing=True).status == "chargeback" and books(db, "parts_held") == 0; db.close()
